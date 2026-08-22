use std::path::Path;

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct BackupInfoContract {
    pub filename: String,
    pub date: String,
    pub size_bytes: i64,
    pub size_human: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct BackupListResponseContract {
    pub backups: Vec<BackupInfoContract>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupListFileContract {
    pub filename: String,
    pub size_bytes: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupListMaterializeRequest {
    pub backups: Vec<BackupListFileContract>,
}

pub fn backup_date_from_filename(filename: &str) -> String {
    if let Some(stripped) = filename.strip_suffix(".tar.gz") {
        return stripped.to_string();
    }

    Path::new(filename)
        .file_stem()
        .and_then(|stem| stem.to_str())
        .unwrap_or(filename)
        .to_string()
}

pub fn humanize_backup_size(size: i64) -> String {
    if size > 1024 * 1024 {
        return format!("{:.1} MB", size as f64 / 1024.0 / 1024.0);
    }
    if size > 1024 {
        return format!("{:.1} KB", size as f64 / 1024.0);
    }
    format!("{size} B")
}

pub fn public_backup_info(file: &BackupListFileContract) -> BackupInfoContract {
    BackupInfoContract {
        filename: file.filename.clone(),
        date: backup_date_from_filename(&file.filename),
        size_bytes: file.size_bytes,
        size_human: humanize_backup_size(file.size_bytes),
    }
}

pub fn materialize_backup_list_response(
    backups: &[BackupListFileContract],
) -> BackupListResponseContract {
    let mut sorted = backups.to_vec();
    sorted.sort_by(|left, right| right.filename.cmp(&left.filename));

    BackupListResponseContract {
        backups: sorted.iter().map(public_backup_info).collect(),
    }
}
