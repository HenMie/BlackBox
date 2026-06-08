use std::env;

use blackbox_api_shell::{
    BackupExportArchiveStorageReadinessMaterializeRequest,
    BackupExportArchiveStorageReadinessSummary, current_backup_artifact_archive_evidence,
    current_export_artifact_archive_evidence,
    materialize_backup_export_archive_storage_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    bind_evidence: bool,
    bind_refs: bool,
}

fn usage() -> &'static str {
    "usage:\n  backup_export_archive_storage_readiness_probe [--compact] [--bind-evidence] [--bind-refs]"
}

fn parse_args(args: &[String]) -> Result<ProbeOptions, DynError> {
    let mut options = ProbeOptions {
        compact: false,
        bind_evidence: false,
        bind_refs: false,
    };
    for arg in args {
        match arg.as_str() {
            "--compact" => options.compact = true,
            "--bind-evidence" => options.bind_evidence = true,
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

fn materialize_probe_summary(
    options: ProbeOptions,
) -> Result<BackupExportArchiveStorageReadinessSummary, DynError> {
    let backup_artifact_evidence = if options.bind_evidence {
        Some(current_backup_artifact_archive_evidence()?)
    } else {
        None
    };
    let export_artifact_evidence = if options.bind_evidence {
        Some(current_export_artifact_archive_evidence()?)
    } else {
        None
    };

    Ok(materialize_backup_export_archive_storage_readiness_summary(
        BackupExportArchiveStorageReadinessMaterializeRequest {
            backup_artifact_evidence,
            export_artifact_evidence,
            backup_list_lookup_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/backup_list_lookup.rs".to_string())
                .unwrap_or_default(),
            backup_start_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/async_job_backup_start.rs".to_string())
                .unwrap_or_default(),
            export_start_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/async_job_export_start.rs".to_string())
                .unwrap_or_default(),
            export_history_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/async_job_export_history.rs".to_string())
                .unwrap_or_default(),
            export_download_ref: options
                .bind_refs
                .then_some(
                    "rust/crates/api-shell/src/async_job_export_download_missing_file.rs"
                        .to_string(),
                )
                .unwrap_or_default(),
            cleanup_handoff_current_ref: options
                .bind_refs
                .then_some(".omx/artifacts/cleanup-handoff-current/summary.json".to_string())
                .unwrap_or_default(),
            storage_artifact_handoff_current_ref: options
                .bind_refs
                .then_some(
                    ".omx/artifacts/storage-artifact-handoff-current/summary.json".to_string(),
                )
                .unwrap_or_default(),
            storage_artifact_blocker_ref: options
                .bind_refs
                .then_some(".omx/artifacts/storage-artifact-blocker/summary.json".to_string())
                .unwrap_or_default(),
        },
    ))
}

fn materialize_probe_summary_json(options: ProbeOptions) -> Result<String, DynError> {
    let summary = materialize_probe_summary(options)?;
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
    fn probe_materializes_unbound_archive_storage_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_evidence: false,
            bind_refs: false,
        })
        .expect("summary should materialize");

        assert_eq!(
            summary.summary_kind,
            "backup_export_archive_storage_readiness"
        );
        assert!(!summary.checks.backup_artifact_evidence_ready);
        assert!(!summary.checks.export_artifact_evidence_ready);
        assert!(!summary.checks.archive_route_catalog_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(!summary.stop_line.storage_artifact_handoff_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
        assert!(!summary.stop_line.python_retirement_ready);
    }

    #[test]
    fn bound_evidence_and_refs_make_packet_ready_but_keep_handoff_false() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_evidence: true,
            bind_refs: true,
        })
        .expect("summary should materialize");

        assert!(summary.checks.backup_artifact_evidence_ready);
        assert!(summary.checks.export_artifact_evidence_ready);
        assert!(summary.stop_line.backup_export_archive_storage_packet_ready);
        assert!(summary.stop_line.backup_artifact_write_discover_ready);
        assert!(summary.stop_line.export_artifact_write_discover_ready);
        assert!(
            !summary
                .stop_line
                .old_python_backup_export_stop_writing_ready
        );
        assert!(!summary.stop_line.old_python_cleanup_disabled_ready);
        assert!(!summary.stop_line.cleanup_handoff_ready);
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
            bind_evidence: true,
            bind_refs: true,
        })
        .expect("json should serialize");
        let value: Value = serde_json::from_str(&json).expect("value should parse");

        assert_eq!(
            value["summary_kind"],
            "backup_export_archive_storage_readiness"
        );
        assert_eq!(
            value["stop_line"]["backup_export_archive_storage_packet_ready"],
            true
        );
        assert_eq!(value["stop_line"]["cleanup_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
