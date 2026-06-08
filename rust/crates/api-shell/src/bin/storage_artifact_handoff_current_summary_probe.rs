use std::env;

use blackbox_api_shell::{
    StorageArtifactHandoffCurrentSummary, StorageArtifactHandoffCurrentSummaryRequest,
    materialize_storage_artifact_handoff_current_summary, storage_artifact_handoff_contracts,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
}

fn usage() -> &'static str {
    "usage:\n  storage_artifact_handoff_current_summary_probe [--compact]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut compact = false;
    for arg in args {
        match arg.as_str() {
            "--compact" => compact = true,
            "-h" | "--help" => {
                println!("{}", usage());
                std::process::exit(0);
            }
            _ => return Err(format!("unexpected argument: {arg}\n{}", usage()).into()),
        }
    }
    Ok(ProbeOptions { compact })
}

fn materialize_probe_summary() -> Result<StorageArtifactHandoffCurrentSummary, DynError> {
    Ok(materialize_storage_artifact_handoff_current_summary(
        StorageArtifactHandoffCurrentSummaryRequest {
            contracts: storage_artifact_handoff_contracts(),
            source_refs: Default::default(),
        },
    )?)
}

fn materialize_probe_summary_json(options: ProbeOptions) -> Result<String, DynError> {
    let summary = materialize_probe_summary()?;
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
    fn probe_materializes_blocked_storage_artifact_summary() {
        let summary = materialize_probe_summary().expect("summary should materialize");

        assert_eq!(summary.summary_kind, "storage_artifact_handoff_current");
        assert_eq!(summary.domains.len(), 5);
        assert!(summary.current_binding_ready);
        assert!(summary.checks.contracts_match_current_truth);
        assert!(summary.checks.contracts_cover_expected_domains);
        assert!(summary.checks.all_storage_domains_still_below_handoff);
        assert!(
            summary
                .checks
                .cleanup_authority_missing_primitives_preserved
        );
        assert!(summary.checks.restore_handoff_still_blocked);
        assert!(summary.checks.media_generated_image_handoff_still_blocked);
        assert!(summary.checks.non_claims_preserved);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.external_storage_signoff_verdict_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.rollback_discoverability_ready);
        assert!(summary.domains.values().all(|domain| !domain.handoff_ready));
        assert!(
            summary
                .domains
                .values()
                .all(|domain| domain.evidence_ref.is_empty())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove storage/artifact ownership handoff.".to_string())
        );
        assert!(
            summary
                .materializer_stop_line
                .contains("does not transfer storage/artifact ownership")
        );
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_nonclaims() {
        let json = materialize_probe_summary_json(ProbeOptions { compact: true })
            .expect("json should serialize");
        let summary: blackbox_api_shell::StorageArtifactHandoffCurrentSummary =
            serde_json::from_str(&json).expect("summary json should parse");
        let value: Value = serde_json::from_str(&json).expect("value should parse");

        assert!(summary.current_binding_ready);
        assert_eq!(value["summary_kind"], "storage_artifact_handoff_current");
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(
            value["stop_line"]["external_storage_signoff_verdict_ready"],
            false
        );
        assert_eq!(value["stop_line"]["rollback_discoverability_ready"], false);
        assert_eq!(
            value["domains"]["cleanup_authority"]["source_handoff_ready"],
            false
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove broad public /api cutover.".to_string())
        );
        assert!(summary.conclusion.contains("not a handoff authorization"));
    }
}
