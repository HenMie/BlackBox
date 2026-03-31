use std::{
    env, fs,
    path::{Path, PathBuf},
    process::Command,
};

use blackbox_api_shell::{BackupListLookupRequest, build_backup_list_lookup_service};
use serde_json::json;
use tokio::runtime::Runtime;
use uuid::Uuid;

type DynError = Box<dyn std::error::Error + Send + Sync + 'static>;

fn usage() -> &'static str {
    "usage:
  storage_mixed_artifact_probe write-compatible-artifacts --storage-root <path> --user-id <uuid> --backup-filename <name.tar.gz> --export-job-id <uuid> --label <label>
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
        stage_dir.join("data.json"),
        serde_json::to_vec_pretty(&payload)?,
    )?;
    fs::write(
        uploads_dir.join(format!("{label}-upload.txt")),
        format!("upload payload from {label}\n"),
    )?;

    let status = Command::new("tar")
        .arg("-czf")
        .arg(archive_path)
        .arg("-C")
        .arg(&stage_dir)
        .arg("data.json")
        .arg("uploads")
        .status()?;
    if !status.success() {
        return Err(format!(
            "tar command failed while creating {}",
            archive_path.display()
        )
        .into());
    }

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

fn export_exists(args: &[String]) -> Result<(), DynError> {
    let storage_root = PathBuf::from(required_flag(args, "--storage-root")?);
    let user_id = Uuid::parse_str(&required_flag(args, "--user-id")?)?;
    let job_id = Uuid::parse_str(&required_flag(args, "--job-id")?)?;
    let exists = storage_root
        .join("exports")
        .join(user_id.to_string())
        .join(format!("{job_id}.tar.gz"))
        .exists();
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
        "list-backups" => list_backups(&args[2..]),
        "export-exists" => export_exists(&args[2..]),
        _ => Err(usage().into()),
    }
}
