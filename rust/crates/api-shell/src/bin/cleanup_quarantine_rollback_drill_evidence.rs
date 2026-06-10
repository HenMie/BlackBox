use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::Duration;

use blackbox_api_shell::{
    CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE, CleanupArtifactClass, CleanupArtifactScope,
    CleanupCandidateFile, CleanupCandidatePlan, CleanupQuarantineReport,
    CleanupQuarantineRestoreReport, CleanupSkipReason, cleanup_artifact_scope,
    cleanup_quarantine_directory, plan_cleanup_candidates_for_scope,
    quarantine_cleanup_candidate_plan, restore_quarantined_cleanup_candidates,
};
use serde::Serialize;
use serde_json::json;
use uuid::Uuid;

const STOP_LINE: &str = "This records Rust cleanup quarantine rollback-drill evidence only: it does not disable Python cleanup, does not prove old-cleaner disablement, does not prove cleanup/storage/artifact handoff, does not prove broad public /api cutover, and does not prove Phase 5 decommission or Python retirement.";
const ARTIFACT_CLASSES: [CleanupArtifactClass; 4] = [
    CleanupArtifactClass::Backup,
    CleanupArtifactClass::Export,
    CleanupArtifactClass::RestoreArtifact,
    CleanupArtifactClass::UploadMediaGeneratedImage,
];

#[derive(Debug)]
struct SeededArtifactClass {
    scope: CleanupArtifactScope,
    keep: usize,
    scoped_quarantined_candidate: CleanupCandidateFile,
    scoped_retained_candidate: CleanupCandidateFile,
    outside_scope_candidate: CleanupCandidateFile,
    expected_outside_skip_reason: CleanupSkipReason,
    restore_conflict_candidate: CleanupCandidateFile,
    seeded_paths: BTreeMap<String, String>,
}

#[derive(Debug, Serialize)]
struct RestoreConflictGuardEvidence {
    report: CleanupQuarantineRestoreReport,
    original_target_preserved: bool,
    quarantine_copy_preserved: bool,
}

#[derive(Debug, Serialize)]
struct ArtifactClassChecks {
    cleanup_quarantine_rollback_drill_ready: bool,
    plan_selected_scoped_candidate: bool,
    quarantine_ready: bool,
    restore_ready: bool,
    restore_conflict_guard_ready: bool,
    outside_scope_candidate_preserved: bool,
    retained_candidate_preserved: bool,
    stop_line_preserves_nonclaims: bool,
}

#[derive(Debug, Serialize)]
struct ArtifactClassEvidence {
    artifact_class: CleanupArtifactClass,
    artifact_class_slug: &'static str,
    keep: usize,
    scope_directory: String,
    quarantine_directory: String,
    seeded_paths: BTreeMap<String, String>,
    quarantine_report: CleanupQuarantineReport,
    restore_report: CleanupQuarantineRestoreReport,
    restore_conflict_guard: RestoreConflictGuardEvidence,
    checks: ArtifactClassChecks,
}

fn display_path(path: &Path) -> String {
    path.to_string_lossy().to_string()
}

fn parse_storage_root() -> Result<PathBuf, String> {
    let mut args = env::args().skip(1);
    while let Some(arg) = args.next() {
        if arg == "--storage-root" {
            let Some(value) = args.next() else {
                return Err("--storage-root requires a value".to_string());
            };
            return Ok(PathBuf::from(value));
        }
        if let Some(value) = arg.strip_prefix("--storage-root=") {
            return Ok(PathBuf::from(value));
        }
        return Err(format!("unsupported argument: {arg}"));
    }
    Ok(env::temp_dir().join(format!(
        "blackbox-cleanup-quarantine-rollback-drill-evidence-{}",
        Uuid::new_v4()
    )))
}

fn artifact_class_slug(artifact_class: CleanupArtifactClass) -> &'static str {
    match artifact_class {
        CleanupArtifactClass::Backup => "backup",
        CleanupArtifactClass::Export => "export",
        CleanupArtifactClass::RestoreArtifact => "restore_artifact",
        CleanupArtifactClass::UploadMediaGeneratedImage => "upload_media_generated_image",
    }
}

fn write_file(path: &Path, contents: &str) -> Result<(), String> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)
            .map_err(|err| format!("create {}: {err}", display_path(parent)))?;
    }
    fs::write(path, contents).map_err(|err| format!("write {}: {err}", display_path(path)))
}

fn path_exists_no_follow(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok()
}

fn artifact_path_exists_no_follow(artifact_class: CleanupArtifactClass, path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| match artifact_class {
        CleanupArtifactClass::RestoreArtifact => metadata.file_type().is_dir(),
        CleanupArtifactClass::Backup
        | CleanupArtifactClass::Export
        | CleanupArtifactClass::UploadMediaGeneratedImage => metadata.file_type().is_file(),
    })
}

fn write_artifact_candidate(
    artifact_class: CleanupArtifactClass,
    path: &Path,
    contents: &str,
) -> Result<(), String> {
    match artifact_class {
        CleanupArtifactClass::RestoreArtifact => {
            fs::create_dir_all(path)
                .map_err(|err| format!("create {}: {err}", display_path(path)))?;
            write_file(&path.join("payload.txt"), contents)
        }
        CleanupArtifactClass::Backup
        | CleanupArtifactClass::Export
        | CleanupArtifactClass::UploadMediaGeneratedImage => write_file(path, contents),
    }
}

fn candidate_for_path(path: &Path) -> Result<CleanupCandidateFile, String> {
    let filename = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| {
            format!(
                "candidate path has no UTF-8 filename: {}",
                display_path(path)
            )
        })?
        .to_string();
    Ok(CleanupCandidateFile {
        filename,
        path: path.to_path_buf(),
    })
}

fn record_seeded_path(paths: &mut BTreeMap<String, String>, label: &str, path: &Path) {
    paths.insert(label.to_string(), display_path(path));
}

fn seed_backup_or_export(
    storage_root: &Path,
    artifact_class: CleanupArtifactClass,
    user_id: Uuid,
    other_user_id: Uuid,
) -> Result<SeededArtifactClass, String> {
    let scope = cleanup_artifact_scope(storage_root, artifact_class, user_id)
        .map_err(|err| err.to_string())?;
    let other_scope = cleanup_artifact_scope(storage_root, artifact_class, other_user_id)
        .map_err(|err| err.to_string())?;
    fs::create_dir_all(&scope.directory)
        .map_err(|err| format!("create {}: {err}", display_path(&scope.directory)))?;
    fs::create_dir_all(&other_scope.directory)
        .map_err(|err| format!("create {}: {err}", display_path(&other_scope.directory)))?;

    let (scoped_quarantined_name, scoped_retained_name, outside_scope_name, restore_conflict_name) =
        match artifact_class {
            CleanupArtifactClass::Backup => (
                "2026-04-01.tar.gz",
                "2026-04-02.tar.gz",
                "2026-04-01.tar.gz",
                "2026-04-03.tar.gz",
            ),
            CleanupArtifactClass::Export => (
                "00000000-0000-0000-0000-000000000001.tar.gz",
                "00000000-0000-0000-0000-000000000002.tar.gz",
                "00000000-0000-0000-0000-000000000001.tar.gz",
                "00000000-0000-0000-0000-000000000003.tar.gz",
            ),
            CleanupArtifactClass::RestoreArtifact
            | CleanupArtifactClass::UploadMediaGeneratedImage => {
                return Err(format!(
                    "unsupported archive seed artifact class: {:?}",
                    artifact_class
                ));
            }
        };
    let scoped_quarantined = scope.directory.join(scoped_quarantined_name);
    let scoped_retained = scope.directory.join(scoped_retained_name);
    let outside_scope = other_scope.directory.join(outside_scope_name);
    let restore_conflict = scope.directory.join(restore_conflict_name);

    write_artifact_candidate(artifact_class, &scoped_quarantined, "old scoped archive\n")?;
    std::thread::sleep(Duration::from_millis(5));
    write_artifact_candidate(artifact_class, &scoped_retained, "new scoped archive\n")?;
    write_artifact_candidate(artifact_class, &outside_scope, "other user's archive\n")?;

    let mut seeded_paths = BTreeMap::new();
    record_seeded_path(
        &mut seeded_paths,
        "scoped_quarantined_candidate",
        &scoped_quarantined,
    );
    record_seeded_path(
        &mut seeded_paths,
        "scoped_retained_candidate",
        &scoped_retained,
    );
    record_seeded_path(&mut seeded_paths, "outside_scope_candidate", &outside_scope);
    record_seeded_path(
        &mut seeded_paths,
        "restore_conflict_candidate",
        &restore_conflict,
    );

    Ok(SeededArtifactClass {
        scope,
        keep: 1,
        scoped_quarantined_candidate: candidate_for_path(&scoped_quarantined)?,
        scoped_retained_candidate: candidate_for_path(&scoped_retained)?,
        outside_scope_candidate: candidate_for_path(&outside_scope)?,
        expected_outside_skip_reason: CleanupSkipReason::OutsideDirectory,
        restore_conflict_candidate: candidate_for_path(&restore_conflict)?,
        seeded_paths,
    })
}

fn seed_restore_artifact(
    storage_root: &Path,
    user_id: Uuid,
    other_user_id: Uuid,
) -> Result<SeededArtifactClass, String> {
    let artifact_class = CleanupArtifactClass::RestoreArtifact;
    let scope = cleanup_artifact_scope(storage_root, artifact_class, user_id)
        .map_err(|err| err.to_string())?;
    fs::create_dir_all(&scope.directory)
        .map_err(|err| format!("create {}: {err}", display_path(&scope.directory)))?;

    let scoped_quarantined = scope
        .directory
        .join(format!(".restore-stage-{user_id}-2026-04-01.tar.gz"));
    let scoped_retained = scope
        .directory
        .join(format!(".restore-backup-{user_id}-2026-04-02.tar.gz"));
    let outside_scope = scope
        .directory
        .join(format!(".restore-stage-{other_user_id}-2026-04-01.tar.gz"));
    let restore_conflict = scope
        .directory
        .join(format!(".restore-stage-{user_id}-2026-04-03.tar.gz"));

    write_artifact_candidate(artifact_class, &scoped_quarantined, "old restore stage\n")?;
    std::thread::sleep(Duration::from_millis(5));
    write_artifact_candidate(artifact_class, &scoped_retained, "new restore backup\n")?;
    write_artifact_candidate(
        artifact_class,
        &outside_scope,
        "other user's restore stage\n",
    )?;

    let mut seeded_paths = BTreeMap::new();
    record_seeded_path(
        &mut seeded_paths,
        "scoped_quarantined_candidate",
        &scoped_quarantined,
    );
    record_seeded_path(
        &mut seeded_paths,
        "scoped_retained_candidate",
        &scoped_retained,
    );
    record_seeded_path(&mut seeded_paths, "outside_scope_candidate", &outside_scope);
    record_seeded_path(
        &mut seeded_paths,
        "restore_conflict_candidate",
        &restore_conflict,
    );

    Ok(SeededArtifactClass {
        scope,
        keep: 1,
        scoped_quarantined_candidate: candidate_for_path(&scoped_quarantined)?,
        scoped_retained_candidate: candidate_for_path(&scoped_retained)?,
        outside_scope_candidate: candidate_for_path(&outside_scope)?,
        expected_outside_skip_reason: CleanupSkipReason::InvalidArchiveName,
        restore_conflict_candidate: candidate_for_path(&restore_conflict)?,
        seeded_paths,
    })
}

fn seed_generated_image(
    storage_root: &Path,
    user_id: Uuid,
    other_user_id: Uuid,
) -> Result<SeededArtifactClass, String> {
    let artifact_class = CleanupArtifactClass::UploadMediaGeneratedImage;
    let scope = cleanup_artifact_scope(storage_root, artifact_class, user_id)
        .map_err(|err| err.to_string())?;
    let month_dir = scope.directory.join("2026").join("04");
    let other_month_dir = storage_root
        .join("uploads")
        .join(other_user_id.to_string())
        .join("2026")
        .join("04");
    fs::create_dir_all(&month_dir)
        .map_err(|err| format!("create {}: {err}", display_path(&month_dir)))?;
    fs::create_dir_all(&other_month_dir)
        .map_err(|err| format!("create {}: {err}", display_path(&other_month_dir)))?;

    let scoped_quarantined = month_dir.join("00000001_generated_old.png");
    let scoped_retained = month_dir.join("00000002_generated_new.webp");
    let plain_upload = month_dir.join("00000003_plain.png");
    let outside_scope = other_month_dir.join("00000001_generated_other.png");
    let restore_conflict = month_dir.join("00000004_generated_conflict.jpg");

    write_artifact_candidate(artifact_class, &scoped_quarantined, "old generated image\n")?;
    std::thread::sleep(Duration::from_millis(5));
    write_artifact_candidate(artifact_class, &scoped_retained, "new generated image\n")?;
    write_artifact_candidate(artifact_class, &plain_upload, "plain user upload\n")?;
    write_artifact_candidate(
        artifact_class,
        &outside_scope,
        "other user's generated image\n",
    )?;

    let mut seeded_paths = BTreeMap::new();
    record_seeded_path(
        &mut seeded_paths,
        "scoped_quarantined_candidate",
        &scoped_quarantined,
    );
    record_seeded_path(
        &mut seeded_paths,
        "scoped_retained_candidate",
        &scoped_retained,
    );
    record_seeded_path(&mut seeded_paths, "plain_upload_preserved", &plain_upload);
    record_seeded_path(&mut seeded_paths, "outside_scope_candidate", &outside_scope);
    record_seeded_path(
        &mut seeded_paths,
        "restore_conflict_candidate",
        &restore_conflict,
    );

    Ok(SeededArtifactClass {
        scope,
        keep: 1,
        scoped_quarantined_candidate: candidate_for_path(&scoped_quarantined)?,
        scoped_retained_candidate: candidate_for_path(&scoped_retained)?,
        outside_scope_candidate: candidate_for_path(&outside_scope)?,
        expected_outside_skip_reason: CleanupSkipReason::OutsideDirectory,
        restore_conflict_candidate: candidate_for_path(&restore_conflict)?,
        seeded_paths,
    })
}

fn seed_artifact_class(
    storage_root: &Path,
    artifact_class: CleanupArtifactClass,
    user_id: Uuid,
    other_user_id: Uuid,
) -> Result<SeededArtifactClass, String> {
    match artifact_class {
        CleanupArtifactClass::Backup | CleanupArtifactClass::Export => {
            seed_backup_or_export(storage_root, artifact_class, user_id, other_user_id)
        }
        CleanupArtifactClass::RestoreArtifact => {
            seed_restore_artifact(storage_root, user_id, other_user_id)
        }
        CleanupArtifactClass::UploadMediaGeneratedImage => {
            seed_generated_image(storage_root, user_id, other_user_id)
        }
    }
}

fn run_artifact_class_drill(
    storage_root: &Path,
    artifact_class: CleanupArtifactClass,
    user_id: Uuid,
    other_user_id: Uuid,
) -> Result<ArtifactClassEvidence, String> {
    let seed = seed_artifact_class(storage_root, artifact_class, user_id, other_user_id)?;
    let mut plan = plan_cleanup_candidates_for_scope(&seed.scope, seed.keep)
        .map_err(|err| format!("plan scoped cleanup candidates: {err}"))?;
    let plan_selected_scoped_candidate = plan.removal_candidates.len() == 1
        && plan.removal_candidates[0].path == seed.scoped_quarantined_candidate.path;
    plan.removal_candidates
        .push(seed.outside_scope_candidate.clone());
    let expected_quarantine_directory = cleanup_quarantine_directory(&plan)
        .ok_or_else(|| "expected scoped quarantine directory".to_string())?;
    let quarantine_report = quarantine_cleanup_candidate_plan(plan)
        .map_err(|err| format!("quarantine scoped cleanup candidates: {err}"))?;
    let quarantined_path = quarantine_report
        .quarantined_candidates
        .first()
        .map(|candidate| candidate.quarantined.path.clone());

    let quarantine_ready = plan_selected_scoped_candidate
        && quarantine_report.quarantined_candidates.len() == 1
        && quarantine_report
            .skipped_candidate_reasons
            .iter()
            .any(|skipped| {
                skipped.reason == seed.expected_outside_skip_reason
                    && skipped.candidate.path == seed.outside_scope_candidate.path
            })
        && !path_exists_no_follow(&seed.scoped_quarantined_candidate.path)
        && quarantined_path
            .as_ref()
            .is_some_and(|path| artifact_path_exists_no_follow(artifact_class, path))
        && artifact_path_exists_no_follow(artifact_class, &seed.scoped_retained_candidate.path)
        && artifact_path_exists_no_follow(artifact_class, &seed.outside_scope_candidate.path)
        && quarantine_report.stop_line == CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE;

    let restore_report = restore_quarantined_cleanup_candidates(&quarantine_report)
        .map_err(|err| format!("restore quarantined cleanup candidates: {err}"))?;
    let restore_ready = restore_report.rollback_drill_ready
        && restore_report.restored_candidates.len() == 1
        && restore_report.skipped_candidates.is_empty()
        && artifact_path_exists_no_follow(artifact_class, &seed.scoped_quarantined_candidate.path)
        && quarantined_path
            .as_ref()
            .is_some_and(|path| !path_exists_no_follow(path))
        && restore_report.stop_line == CLEANUP_QUARANTINE_ROLLBACK_DRILL_STOP_LINE;

    write_artifact_candidate(
        artifact_class,
        &seed.restore_conflict_candidate.path,
        "restore-conflict original\n",
    )?;
    let conflict_quarantine_report = quarantine_cleanup_candidate_plan(CleanupCandidatePlan {
        artifact_class,
        directory: seed.scope.directory.clone(),
        directory_exists: true,
        owner_user_id: Some(user_id),
        keep: 0,
        retained_candidates: vec![],
        removal_candidates: vec![seed.restore_conflict_candidate.clone()],
        ignored_non_archive_count: 0,
    })
    .map_err(|err| format!("quarantine conflict candidate: {err}"))?;
    let conflict_quarantined_path = conflict_quarantine_report
        .quarantined_candidates
        .first()
        .map(|candidate| candidate.quarantined.path.clone())
        .ok_or_else(|| "expected conflict candidate quarantine path".to_string())?;
    write_artifact_candidate(
        artifact_class,
        &seed.restore_conflict_candidate.path,
        "new conflicting restore target\n",
    )?;
    let conflict_restore_report =
        restore_quarantined_cleanup_candidates(&conflict_quarantine_report)
            .map_err(|err| format!("restore conflict candidate: {err}"))?;
    let restore_conflict_guard_ready = !conflict_restore_report.rollback_drill_ready
        && conflict_restore_report.restored_candidates.is_empty()
        && conflict_restore_report
            .skipped_candidate_reasons
            .iter()
            .any(|skipped| skipped.reason == CleanupSkipReason::RestoreTargetExists)
        && artifact_path_exists_no_follow(artifact_class, &seed.restore_conflict_candidate.path)
        && artifact_path_exists_no_follow(artifact_class, &conflict_quarantined_path);

    let stop_line_preserves_nonclaims = STOP_LINE.contains("does not disable Python cleanup")
        && STOP_LINE.contains("does not prove cleanup/storage/artifact handoff")
        && STOP_LINE.contains("does not prove broad public /api cutover")
        && STOP_LINE.contains("Python retirement")
        && quarantine_report
            .stop_line
            .contains("does not prove old-cleaner disablement")
        && quarantine_report
            .stop_line
            .contains("storage/artifact handoff")
        && quarantine_report.stop_line.contains("broad /api cutover")
        && quarantine_report.stop_line.contains("Python retirement")
        && restore_report
            .stop_line
            .contains("does not prove old-cleaner disablement")
        && restore_report
            .stop_line
            .contains("storage/artifact handoff")
        && restore_report.stop_line.contains("broad /api cutover")
        && restore_report.stop_line.contains("Python retirement");
    let cleanup_quarantine_rollback_drill_ready =
        quarantine_ready && restore_ready && restore_conflict_guard_ready;

    Ok(ArtifactClassEvidence {
        artifact_class,
        artifact_class_slug: artifact_class_slug(artifact_class),
        keep: seed.keep,
        scope_directory: display_path(&seed.scope.directory),
        quarantine_directory: display_path(&expected_quarantine_directory),
        seeded_paths: seed.seeded_paths,
        quarantine_report,
        restore_report,
        restore_conflict_guard: RestoreConflictGuardEvidence {
            report: conflict_restore_report,
            original_target_preserved: artifact_path_exists_no_follow(
                artifact_class,
                &seed.restore_conflict_candidate.path,
            ),
            quarantine_copy_preserved: artifact_path_exists_no_follow(
                artifact_class,
                &conflict_quarantined_path,
            ),
        },
        checks: ArtifactClassChecks {
            cleanup_quarantine_rollback_drill_ready,
            plan_selected_scoped_candidate,
            quarantine_ready,
            restore_ready,
            restore_conflict_guard_ready,
            outside_scope_candidate_preserved: artifact_path_exists_no_follow(
                artifact_class,
                &seed.outside_scope_candidate.path,
            ),
            retained_candidate_preserved: artifact_path_exists_no_follow(
                artifact_class,
                &seed.scoped_retained_candidate.path,
            ),
            stop_line_preserves_nonclaims,
        },
    })
}

fn main() -> Result<(), String> {
    let storage_root = parse_storage_root()?;
    if path_exists_no_follow(&storage_root) {
        fs::remove_dir_all(&storage_root)
            .map_err(|err| format!("remove existing {}: {err}", display_path(&storage_root)))?;
    }
    fs::create_dir_all(&storage_root)
        .map_err(|err| format!("create {}: {err}", display_path(&storage_root)))?;

    let user_id =
        Uuid::parse_str("00000000-0000-0000-0000-00000000c1ea").map_err(|err| err.to_string())?;
    let other_user_id =
        Uuid::parse_str("00000000-0000-0000-0000-00000000c1eb").map_err(|err| err.to_string())?;

    let mut class_evidence = Vec::new();
    for artifact_class in ARTIFACT_CLASSES {
        class_evidence.push(run_artifact_class_drill(
            &storage_root,
            artifact_class,
            user_id,
            other_user_id,
        )?);
    }

    let covered_artifact_classes = class_evidence
        .iter()
        .map(|evidence| evidence.artifact_class_slug)
        .collect::<Vec<_>>();
    let ready_by_artifact_class = class_evidence
        .iter()
        .map(|evidence| {
            (
                evidence.artifact_class_slug,
                evidence.checks.cleanup_quarantine_rollback_drill_ready,
            )
        })
        .collect::<BTreeMap<_, _>>();
    let ready = class_evidence
        .iter()
        .all(|evidence| evidence.checks.cleanup_quarantine_rollback_drill_ready)
        && covered_artifact_classes.len() == ARTIFACT_CLASSES.len();
    let stop_line_preserves_nonclaims = class_evidence
        .iter()
        .all(|evidence| evidence.checks.stop_line_preserves_nonclaims);

    let summary = json!({
        "generated_by": "blackbox-api-shell cleanup_quarantine_rollback_drill_evidence",
        "storage_root": display_path(&storage_root),
        "user_id": user_id.to_string(),
        "other_user_id": other_user_id.to_string(),
        "artifact_classes": covered_artifact_classes,
        "artifact_class_evidence": class_evidence,
        "checks": {
            "cleanup_quarantine_rollback_drill_ready": ready,
            "all_artifact_classes_covered": ready_by_artifact_class.len() == ARTIFACT_CLASSES.len(),
            "ready_by_artifact_class": ready_by_artifact_class,
            "stop_line_preserves_nonclaims": stop_line_preserves_nonclaims,
        },
        "cleanup_authority_current_patch_shape": {
            "rollback_discoverability": {
                "ready": ready,
                "evidence_ref": "<artifact-dir>/cleanup-quarantine-rollback-drill-summary.json",
                "artifact_classes": ["backup", "export", "restore_artifact", "upload_media_generated_image"],
                "ready_by_artifact_class": ready_by_artifact_class,
            },
            "old_python_cleaner_disabled": {
                "ready": false,
                "evidence_ref": "",
                "reason": "This runner only drills Rust quarantine/restore rollback safety and does not disable or remove the old Python cleanup path."
            }
        },
        "stop_line": {
            "cleanup_quarantine_rollback_drill_ready": ready,
            "old_python_cleaner_disabled": false,
            "cleanup_handoff": false,
            "storage_artifact_handoff": false,
            "broad_api_cutover": false,
            "phase5_decommission": false,
            "python_retirement": false,
        },
        "non_claims": [
            "This records Rust cleanup quarantine rollback-drill evidence only.",
            "It does not disable Python cleanup.",
            "It does not prove old-cleaner disablement.",
            "It does not prove cleanup/storage/artifact handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement."
        ],
        "stop_line_text": STOP_LINE,
    });

    println!(
        "{}",
        serde_json::to_string_pretty(&summary).map_err(|err| err.to_string())?
    );

    fs::remove_dir_all(&storage_root)
        .map_err(|err| format!("cleanup {}: {err}", display_path(&storage_root)))?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::{env, fs};

    use blackbox_api_shell::CleanupArtifactClass;
    use uuid::Uuid;

    use super::{
        ARTIFACT_CLASSES, artifact_path_exists_no_follow, path_exists_no_follow,
        run_artifact_class_drill,
    };

    #[test]
    fn all_artifact_class_drills_generate_ready_evidence() {
        let root = env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-field-evidence-all-classes-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-00000000c1ea")
            .expect("fixed user id should parse");
        let other_user_id = Uuid::parse_str("00000000-0000-0000-0000-00000000c1eb")
            .expect("fixed other user id should parse");

        for artifact_class in ARTIFACT_CLASSES {
            let evidence = run_artifact_class_drill(&root, artifact_class, user_id, other_user_id)
                .expect("artifact class drill should produce evidence");
            assert!(
                evidence.checks.cleanup_quarantine_rollback_drill_ready,
                "{artifact_class:?} should produce ready quarantine rollback evidence"
            );
            assert!(
                evidence.checks.stop_line_preserves_nonclaims,
                "{artifact_class:?} must preserve non-claim stop lines"
            );
        }

        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn artifact_path_exists_no_follow_matches_artifact_class_shape() {
        let root = env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-field-evidence-shape-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        let regular = root.join("2026-04-01.tar.gz");
        let directory = root.join(".restore-stage-2026-04-01.tar.gz");
        fs::write(&regular, b"backup").expect("regular file should be writable");
        fs::create_dir_all(&directory).expect("restore artifact directory should be creatable");

        assert!(artifact_path_exists_no_follow(
            CleanupArtifactClass::Backup,
            &regular
        ));
        assert!(!artifact_path_exists_no_follow(
            CleanupArtifactClass::Backup,
            &directory
        ));
        assert!(artifact_path_exists_no_follow(
            CleanupArtifactClass::RestoreArtifact,
            &directory
        ));
        assert!(!artifact_path_exists_no_follow(
            CleanupArtifactClass::RestoreArtifact,
            &regular
        ));
        assert!(!artifact_path_exists_no_follow(
            CleanupArtifactClass::Export,
            &root.join("missing.tar.gz")
        ));

        let _ = fs::remove_dir_all(root);
    }

    #[test]
    #[cfg(unix)]
    fn artifact_path_exists_no_follow_rejects_symlinked_file_evidence() {
        let root = env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-field-evidence-symlink-file-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-field-evidence-symlink-file-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        fs::create_dir_all(&outside_root).expect("outside root should be creatable");
        let outside_artifact = outside_root.join("2026-04-01.tar.gz");
        fs::write(&outside_artifact, b"outside backup")
            .expect("outside artifact should be writable");
        let symlink_artifact = root.join("2026-04-01.tar.gz");
        std::os::unix::fs::symlink(&outside_artifact, &symlink_artifact)
            .expect("artifact symlink should be creatable");

        assert!(path_exists_no_follow(&symlink_artifact));
        assert!(!artifact_path_exists_no_follow(
            CleanupArtifactClass::Backup,
            &symlink_artifact
        ));
        assert!(
            fs::symlink_metadata(&symlink_artifact)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "evidence helper must not follow symlinked artifact leaves"
        );
        assert!(outside_artifact.exists());

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_root);
    }

    #[test]
    #[cfg(unix)]
    fn artifact_path_exists_no_follow_rejects_symlinked_restore_directory_evidence() {
        let root = env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-field-evidence-symlink-dir-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-cleanup-quarantine-field-evidence-symlink-dir-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        let outside_restore = outside_root.join(".restore-stage-2026-04-01.tar.gz");
        fs::create_dir_all(&outside_restore).expect("outside restore dir should be creatable");
        let symlink_restore = root.join(".restore-stage-2026-04-01.tar.gz");
        std::os::unix::fs::symlink(&outside_restore, &symlink_restore)
            .expect("restore symlink should be creatable");

        assert!(path_exists_no_follow(&symlink_restore));
        assert!(!artifact_path_exists_no_follow(
            CleanupArtifactClass::RestoreArtifact,
            &symlink_restore
        ));
        assert!(
            fs::symlink_metadata(&symlink_restore)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "evidence helper must not follow symlinked restore artifact leaves"
        );
        assert!(outside_restore.exists());

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_root);
    }
}
