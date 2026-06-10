use std::{
    env, fs,
    path::{Path, PathBuf},
};

use blackbox_api_shell::{
    BackupListLookupRequest, build_backup_list_lookup_service, write_storage_archive,
};
use serde_json::json;
use tokio::runtime::Runtime;
use uuid::Uuid;

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

fn usage() -> &'static str {
    "usage:
  storage_mixed_artifact_probe write-compatible-artifacts --storage-root <path> --user-id <uuid> --backup-filename <name.tar.gz> --export-job-id <uuid> --label <label>
  storage_mixed_artifact_probe write-backup-archive --storage-root <path> --user-id <uuid> --backup-filename <name.tar.gz> --label <label>
  storage_mixed_artifact_probe list-backups --storage-root <path> --user-id <uuid>
  storage_mixed_artifact_probe export-exists --storage-root <path> --user-id <uuid> --job-id <uuid>"
}

fn required_flag(args: &[String], flag: &str) -> Result<String, DynError> {
    let idx = args
        .iter()
        .position(|arg| arg == flag)
        .ok_or_else(|| format!("missing required flag: {flag}"))?;
    args.get(idx + 1)
        .cloned()
        .ok_or_else(|| format!("missing value after {flag}").into())
}

fn create_archive(archive_path: &Path, label: &str) -> Result<(), DynError> {
    let parent = archive_path
        .parent()
        .ok_or_else(|| format!("archive path has no parent: {}", archive_path.display()))?;
    fs::create_dir_all(parent)?;

    let stage_dir = parent.join(format!(".storage-probe-stage-{}", Uuid::new_v4()));
    let uploads_dir = stage_dir.join("uploads");
    fs::create_dir_all(&uploads_dir)?;

    let payload = json!({
        "user": {
            "username": format!("storage-probe-{label}"),
            "timezone": "Asia/Shanghai"
        },
        "ai_characters": [],
        "conversations": [],
        "messages": []
    });
    fs::write(
        uploads_dir.join(format!("{label}-upload.txt")),
        format!("upload payload from {label}\n"),
    )?;

    write_storage_archive(archive_path, &payload, &uploads_dir)?;

    fs::remove_dir_all(stage_dir)?;
    Ok(())
}

fn write_compatible_artifacts(args: &[String]) -> Result<(), DynError> {
    let storage_root = PathBuf::from(required_flag(args, "--storage-root")?);
    let user_id = Uuid::parse_str(&required_flag(args, "--user-id")?)?;
    let backup_filename = required_flag(args, "--backup-filename")?;
    let export_job_id = Uuid::parse_str(&required_flag(args, "--export-job-id")?)?;
    let label = required_flag(args, "--label")?;

    let backup_path = storage_root
        .join("backups")
        .join(user_id.to_string())
        .join(&backup_filename);
    let export_path = storage_root
        .join("exports")
        .join(user_id.to_string())
        .join(format!("{export_job_id}.tar.gz"));

    create_archive(&backup_path, &format!("{label}-backup"))?;
    create_archive(&export_path, &format!("{label}-export"))?;

    println!(
        "{}",
        serde_json::to_string_pretty(&json!({
            "backup_path": backup_path,
            "export_path": export_path,
        }))?
    );
    Ok(())
}

fn write_backup_archive(args: &[String]) -> Result<(), DynError> {
    let storage_root = PathBuf::from(required_flag(args, "--storage-root")?);
    let user_id = Uuid::parse_str(&required_flag(args, "--user-id")?)?;
    let backup_filename = required_flag(args, "--backup-filename")?;
    let label = required_flag(args, "--label")?;

    let backup_path = storage_root
        .join("backups")
        .join(user_id.to_string())
        .join(&backup_filename);

    create_archive(&backup_path, &label)?;

    println!(
        "{}",
        serde_json::to_string_pretty(&json!({
            "backup_path": backup_path,
        }))?
    );
    Ok(())
}

fn list_backups(args: &[String]) -> Result<(), DynError> {
    let storage_root = required_flag(args, "--storage-root")?;
    let user_id = Uuid::parse_str(&required_flag(args, "--user-id")?)?;
    let service = build_backup_list_lookup_service(&storage_root);
    let runtime = Runtime::new()?;
    let backups = runtime.block_on(async {
        service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
    })?;
    println!("{}", serde_json::to_string_pretty(&backups)?);
    Ok(())
}

fn export_archive_path(storage_root: &Path, user_id: Uuid, job_id: Uuid) -> PathBuf {
    storage_root
        .join("exports")
        .join(user_id.to_string())
        .join(format!("{job_id}.tar.gz"))
}

fn directory_exists_no_follow(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_dir())
}

fn export_archive_exists_no_follow(storage_root: &Path, user_id: Uuid, job_id: Uuid) -> bool {
    if !directory_exists_no_follow(storage_root) {
        return false;
    }
    let exports_dir = storage_root.join("exports");
    if !directory_exists_no_follow(&exports_dir) {
        return false;
    }
    let user_export_dir = exports_dir.join(user_id.to_string());
    if !directory_exists_no_follow(&user_export_dir) {
        return false;
    }
    fs::symlink_metadata(export_archive_path(storage_root, user_id, job_id))
        .is_ok_and(|metadata| metadata.file_type().is_file())
}

fn export_exists(args: &[String]) -> Result<(), DynError> {
    let storage_root = PathBuf::from(required_flag(args, "--storage-root")?);
    let user_id = Uuid::parse_str(&required_flag(args, "--user-id")?)?;
    let job_id = Uuid::parse_str(&required_flag(args, "--job-id")?)?;
    let exists = export_archive_exists_no_follow(&storage_root, user_id, job_id);
    println!(
        "{}",
        serde_json::to_string_pretty(&json!({
            "job_id": job_id,
            "exists": exists,
        }))?
    );
    Ok(())
}

fn main() -> Result<(), DynError> {
    let args: Vec<String> = env::args().collect();
    let Some(command) = args.get(1).map(String::as_str) else {
        return Err(usage().into());
    };

    match command {
        "write-compatible-artifacts" => write_compatible_artifacts(&args[2..]),
        "write-backup-archive" => write_backup_archive(&args[2..]),
        "list-backups" => list_backups(&args[2..]),
        "export-exists" => export_exists(&args[2..]),
        _ => Err(usage().into()),
    }
}

#[cfg(test)]
mod tests {
    use std::{env, fs, io::Read};

    use blackbox_api_shell::BackupListLookupRequest;
    use uuid::Uuid;

    use super::{
        build_backup_list_lookup_service, create_archive, export_archive_exists_no_follow,
    };

    #[tokio::test]
    async fn create_archive_output_is_backup_list_visible() {
        let storage_root =
            env::temp_dir().join(format!("blackbox-storage-probe-test-{}", Uuid::new_v4()));
        let user_id = Uuid::new_v4();
        let backup_path = storage_root
            .join("backups")
            .join(user_id.to_string())
            .join("2026-04-20.tar.gz");

        create_archive(&backup_path, "rust-backup-proof").expect("archive should be written");

        let service = build_backup_list_lookup_service(
            storage_root
                .to_str()
                .expect("temp storage root should be unicode"),
        );
        let backups = service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
            .expect("backup list should read probe archive");
        assert_eq!(backups.len(), 1);
        assert_eq!(backups[0].filename, "2026-04-20.tar.gz");
        assert!(backups[0].size_bytes > 0);

        let file = fs::File::open(&backup_path).expect("archive should exist");
        let decoder = flate2::read::GzDecoder::new(file);
        let mut archive = tar::Archive::new(decoder);
        let mut names = Vec::new();
        let mut upload_body = None;
        for entry in archive.entries().expect("entries should read") {
            let mut entry = entry.expect("entry should read");
            let path = entry
                .path()
                .expect("entry path")
                .to_string_lossy()
                .to_string();
            if path == "uploads/rust-backup-proof-upload.txt" {
                let mut body = String::new();
                entry
                    .read_to_string(&mut body)
                    .expect("upload entry should read");
                upload_body = Some(body);
            }
            names.push(path);
        }
        assert!(names.iter().any(|name| name == "data.json"));
        assert_eq!(
            upload_body.as_deref(),
            Some("upload payload from rust-backup-proof\n")
        );

        let _ = fs::remove_dir_all(storage_root);
    }

    #[test]
    fn export_archive_exists_no_follow_reports_regular_archive_only() {
        let storage_root =
            env::temp_dir().join(format!("blackbox-storage-export-exists-{}", Uuid::new_v4()));
        let user_id = Uuid::new_v4();
        let job_id = Uuid::new_v4();
        let export_path = storage_root
            .join("exports")
            .join(user_id.to_string())
            .join(format!("{job_id}.tar.gz"));
        fs::create_dir_all(export_path.parent().expect("export parent"))
            .expect("export parent should be creatable");
        fs::write(&export_path, b"export archive").expect("export archive should be writable");
        let directory_job_id = Uuid::new_v4();
        let directory_path = storage_root
            .join("exports")
            .join(user_id.to_string())
            .join(format!("{directory_job_id}.tar.gz"));
        fs::create_dir_all(&directory_path).expect("directory-shaped export should be creatable");

        assert!(export_archive_exists_no_follow(
            &storage_root,
            user_id,
            job_id
        ));
        assert!(!export_archive_exists_no_follow(
            &storage_root,
            user_id,
            directory_job_id
        ));
        assert!(!export_archive_exists_no_follow(
            &storage_root,
            user_id,
            Uuid::new_v4()
        ));

        let _ = fs::remove_dir_all(storage_root);
    }

    #[test]
    #[cfg(unix)]
    fn export_archive_exists_no_follow_rejects_symlinked_export_leaf() {
        let storage_root = env::temp_dir().join(format!(
            "blackbox-storage-export-leaf-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-storage-export-leaf-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let job_id = Uuid::new_v4();
        let export_dir = storage_root.join("exports").join(user_id.to_string());
        fs::create_dir_all(&export_dir).expect("export dir should be creatable");
        fs::create_dir_all(&outside_root).expect("outside root should be creatable");
        let outside_export = outside_root.join("outside.tar.gz");
        fs::write(&outside_export, b"outside export").expect("outside export should be writable");
        let symlink_export = export_dir.join(format!("{job_id}.tar.gz"));
        std::os::unix::fs::symlink(&outside_export, &symlink_export)
            .expect("export symlink should be creatable");

        assert!(!export_archive_exists_no_follow(
            &storage_root,
            user_id,
            job_id
        ));
        assert!(
            fs::symlink_metadata(&symlink_export)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "probe must not replace or follow symlinked export leaves"
        );
        assert!(outside_export.exists());

        let _ = fs::remove_dir_all(storage_root);
        let _ = fs::remove_dir_all(outside_root);
    }

    #[test]
    #[cfg(unix)]
    fn export_archive_exists_no_follow_rejects_symlinked_export_parent() {
        let storage_root = env::temp_dir().join(format!(
            "blackbox-storage-export-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-storage-export-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let job_id = Uuid::new_v4();
        let outside_export_dir = outside_root.join(user_id.to_string());
        fs::create_dir_all(&storage_root).expect("storage root should be creatable");
        fs::create_dir_all(&outside_export_dir).expect("outside export dir should be creatable");
        let outside_export = outside_export_dir.join(format!("{job_id}.tar.gz"));
        fs::write(&outside_export, b"outside export").expect("outside export should be writable");
        let exports_dir = storage_root.join("exports");
        std::os::unix::fs::symlink(&outside_root, &exports_dir)
            .expect("exports parent symlink should be creatable");

        assert!(!export_archive_exists_no_follow(
            &storage_root,
            user_id,
            job_id
        ));
        assert!(
            fs::symlink_metadata(&exports_dir)
                .expect("exports symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "probe must not replace or follow symlinked export parents"
        );
        assert!(outside_export.exists());

        let _ = fs::remove_dir_all(storage_root);
        let _ = fs::remove_dir_all(outside_root);
    }
}
