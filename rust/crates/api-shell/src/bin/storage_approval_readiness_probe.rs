use std::env;

use blackbox_api_shell::{
    StorageApprovalReadinessMaterializeRequest, StorageApprovalReadinessSummary,
    StorageApprovalVerdict, materialize_storage_approval_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    sample_verdict: bool,
}

fn usage() -> &'static str {
    "usage:\n  storage_approval_readiness_probe [--compact] [--sample-verdict]"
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

fn sample_storage_approval_verdict() -> StorageApprovalVerdict {
    StorageApprovalVerdict {
        external_storage_approver_identity: "storage-reviewer".to_string(),
        verdict: "approved".to_string(),
        verdict_date: "2026-06-02".to_string(),
        approved_artifact_classes: vec![
            "backup_artifact".to_string(),
            "export_artifact".to_string(),
            "restore_artifact".to_string(),
            "upload_media_generated_image".to_string(),
        ],
        cleanup_handoff_summary_ref: ".omx/artifacts/cleanup-handoff-current/summary.json"
            .to_string(),
        route_owner_manifest_storage_flip_ref:
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json".to_string(),
        storage_migration_adr_approval_ref:
            ".omx/artifacts/storage-migration-adr-approval-current/summary.json".to_string(),
        remaining_preconditions: vec![],
        owner_handoff_claimed: false,
    }
}

fn materialize_probe_summary(options: ProbeOptions) -> StorageApprovalReadinessSummary {
    materialize_storage_approval_readiness_summary(StorageApprovalReadinessMaterializeRequest {
        storage_approval_verdict: options.sample_verdict.then(sample_storage_approval_verdict),
    })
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
    fn probe_materializes_approver_pending_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_verdict: false,
        });

        assert_eq!(summary.summary_kind, "storage_approval_readiness");
        assert!(summary.stop_line.storage_approval_readiness_truth_ready);
        assert!(!summary.stop_line.storage_approval_verdict_ready);
        assert!(!summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(!summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert_eq!(summary.missing_approved_artifact_classes.len(), 4);
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove storage/artifact ownership handoff.".to_string())
        );
        assert!(
            summary
                .non_claims
                .contains(&"It does not prove Python retirement.".to_string())
        );
    }

    #[test]
    fn sample_verdict_probe_stays_approval_only() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_verdict: true,
        });

        assert!(
            summary
                .storage_approval_current_verdict
                .storage_approval_verdict_ready
        );
        assert!(summary.stop_line.storage_approval_verdict_ready);
        assert!(summary.stop_line.cleanup_handoff_evidence_summary_ready);
        assert!(summary.stop_line.route_owner_manifest_storage_flip_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.broad_api_cutover_ready);
        assert!(!summary.stop_line.python_retirement_ready);
        assert!(summary.conclusion.contains("approval-only"));
    }

    #[test]
    fn sample_verdict_probe_uses_artifact_summary_dependency_refs() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            sample_verdict: true,
        });
        let verdict = summary
            .storage_approval_verdict
            .expect("sample verdict should be present");

        assert!(
            verdict
                .cleanup_handoff_summary_ref
                .starts_with(".omx/artifacts/")
        );
        assert!(
            verdict
                .cleanup_handoff_summary_ref
                .ends_with("/summary.json")
        );
        assert!(
            verdict
                .route_owner_manifest_storage_flip_ref
                .starts_with(".omx/artifacts/")
        );
        assert!(
            verdict
                .route_owner_manifest_storage_flip_ref
                .ends_with("/summary.json")
        );
        assert!(
            verdict
                .storage_migration_adr_approval_ref
                .starts_with(".omx/artifacts/")
        );
        assert!(
            verdict
                .storage_migration_adr_approval_ref
                .ends_with("/summary.json")
        );
    }

    #[test]
    fn compact_probe_json_round_trips_and_preserves_stop_lines() {
        let json = materialize_probe_summary_json(ProbeOptions {
            compact: true,
            sample_verdict: false,
        })
        .expect("json should serialize");
        let summary: blackbox_api_shell::StorageApprovalReadinessSummary =
            serde_json::from_str(&json).expect("summary should parse");
        let value: Value = serde_json::from_str(&json).expect("value should parse");

        assert!(summary.stop_line.storage_approval_readiness_truth_ready);
        assert_eq!(value["summary_kind"], "storage_approval_readiness");
        assert_eq!(value["stop_line"]["storage_approval_verdict_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
        assert!(
            summary
                .materializer_stop_line
                .contains("does not transfer storage/artifact ownership")
        );
    }
}
