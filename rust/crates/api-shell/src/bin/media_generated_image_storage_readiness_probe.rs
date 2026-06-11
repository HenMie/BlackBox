use std::env;

use blackbox_api_shell::{
    MediaGeneratedImageStorageReadinessMaterializeRequest,
    MediaGeneratedImageStorageReadinessSummary,
    current_generated_image_rollback_visibility_prepare,
    current_generated_image_upload_link_visibility_evidence,
    current_media_upload_delete_absence_evidence, current_media_upload_write_visibility_evidence,
    current_upload_media_generated_image_cleanup_evidence,
    materialize_media_generated_image_storage_readiness_summary,
};

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct ProbeOptions {
    compact: bool,
    bind_evidence: bool,
    bind_refs: bool,
}

fn usage() -> &'static str {
    "usage:\n  media_generated_image_storage_readiness_probe [--compact] [--bind-evidence] [--bind-refs]"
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
) -> Result<MediaGeneratedImageStorageReadinessSummary, DynError> {
    Ok(materialize_media_generated_image_storage_readiness_summary(
        MediaGeneratedImageStorageReadinessMaterializeRequest {
            media_upload_evidence: if options.bind_evidence {
                Some(current_media_upload_write_visibility_evidence()?)
            } else {
                None
            },
            media_upload_delete_absence_evidence: if options.bind_evidence {
                Some(current_media_upload_delete_absence_evidence()?)
            } else {
                None
            },
            generated_image_evidence: if options.bind_evidence {
                Some(current_generated_image_upload_link_visibility_evidence()?)
            } else {
                None
            },
            cleanup_evidence: if options.bind_evidence {
                Some(current_upload_media_generated_image_cleanup_evidence()?)
            } else {
                None
            },
            rollback_prepare: if options.bind_evidence {
                Some(current_generated_image_rollback_visibility_prepare()?)
            } else {
                None
            },
            media_upload_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/media_upload.rs".to_string())
                .unwrap_or_default(),
            media_storage_path_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/media_storage_path.rs".to_string())
                .unwrap_or_default(),
            media_asset_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/media_asset.rs".to_string())
                .unwrap_or_default(),
            message_media_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/message_media.rs".to_string())
                .unwrap_or_default(),
            public_media_route_ref: options
                .bind_refs
                .then_some("rust/crates/api-shell/src/public_api/media.rs".to_string())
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
    fn probe_materializes_unbound_media_generated_image_without_handoff_claims() {
        let summary = materialize_probe_summary(ProbeOptions {
            compact: false,
            bind_evidence: false,
            bind_refs: false,
        })
        .expect("summary should materialize");

        assert_eq!(
            summary.summary_kind,
            "media_generated_image_storage_readiness"
        );
        assert!(!summary.checks.media_upload_evidence_ready);
        assert!(!summary.checks.media_upload_delete_absence_evidence_ready);
        assert!(!summary.checks.generated_image_evidence_ready);
        assert!(!summary.checks.cleanup_evidence_ready);
        assert!(!summary.checks.rollback_prepare_ready);
        assert!(!summary.checks.media_generated_image_refs_bound);
        assert!(!summary.checks.cleanup_and_storage_blocker_refs_bound);
        assert!(summary.checks.old_owner_stop_writing_still_open);
        assert!(summary.checks.cleanup_handoff_still_blocked);
        assert!(!summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(!summary.stop_line.generated_image_runtime_owner_ready);
        assert!(!summary.stop_line.public_media_route_owner_ready);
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

        assert!(summary.checks.media_upload_evidence_ready);
        assert!(summary.checks.media_upload_delete_absence_evidence_ready);
        assert!(summary.checks.generated_image_evidence_ready);
        assert!(summary.checks.cleanup_evidence_ready);
        assert!(summary.checks.rollback_prepare_ready);
        assert!(summary.stop_line.media_generated_image_storage_packet_ready);
        assert!(summary.stop_line.media_upload_write_discover_ready);
        assert!(summary.stop_line.media_upload_delete_absence_ready);
        assert!(summary.stop_line.generated_image_write_link_discover_ready);
        assert!(
            summary
                .stop_line
                .upload_media_generated_image_cleanup_evidence_ready
        );
        assert!(
            summary
                .stop_line
                .generated_image_rollback_visibility_prepare_ready
        );
        assert!(!summary.stop_line.generated_image_runtime_owner_ready);
        assert!(!summary.stop_line.public_media_route_owner_ready);
        assert!(
            !summary
                .stop_line
                .old_python_media_generated_image_stop_writing_ready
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
        let value: Value = serde_json::from_str(&json).expect("json should parse");

        assert_eq!(
            value["summary_kind"],
            "media_generated_image_storage_readiness"
        );
        assert_eq!(
            value["stop_line"]["media_generated_image_storage_packet_ready"],
            true
        );
        assert_eq!(
            value["stop_line"]["media_upload_delete_absence_ready"],
            true
        );
        assert_eq!(
            value["stop_line"]["generated_image_runtime_owner_ready"],
            false
        );
        assert_eq!(value["stop_line"]["public_media_route_owner_ready"], false);
        assert_eq!(value["stop_line"]["cleanup_handoff_ready"], false);
        assert_eq!(value["stop_line"]["storage_artifact_handoff_ready"], false);
        assert_eq!(value["stop_line"]["python_retirement_ready"], false);
    }
}
