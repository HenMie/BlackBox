use std::{fs, path::PathBuf, sync::Arc};

use async_trait::async_trait;
use serde::{Deserialize, Serialize};
use thiserror::Error;
use uuid::Uuid;

use crate::BackupListFileContract;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupListLookupRequest {
    pub user_id: Uuid,
}

#[derive(Debug, Error)]
pub enum BackupListLookupError {
    #[error(transparent)]
    Io(#[from] std::io::Error),
}

#[async_trait]
pub trait BackupListLookupPort: Send + Sync {
    async fn load_backup_list(
        &self,
        request: &BackupListLookupRequest,
    ) -> Result<Vec<BackupListFileContract>, BackupListLookupError>;
}

#[derive(Debug, Clone)]
pub struct FsBackupListLookupService {
    storage_root: PathBuf,
}

impl FsBackupListLookupService {
    pub fn new(storage_root: PathBuf) -> Self {
        Self { storage_root }
    }

    fn backup_dir(&self, user_id: Uuid) -> PathBuf {
        self.storage_root.join("backups").join(user_id.to_string())
    }
}

#[async_trait]
impl BackupListLookupPort for FsBackupListLookupService {
    async fn load_backup_list(
        &self,
        request: &BackupListLookupRequest,
    ) -> Result<Vec<BackupListFileContract>, BackupListLookupError> {
        let backup_dir = self.backup_dir(request.user_id);
        if !backup_dir.exists() {
            return Ok(vec![]);
        }

        let mut backups = vec![];
        for entry in fs::read_dir(backup_dir)? {
            let entry = entry?;
            let path = entry.path();
            if !path.is_file() {
                continue;
            }

            let filename = match path.file_name().and_then(|name| name.to_str()) {
                Some(filename) if filename.ends_with(".tar.gz") => filename.to_string(),
                _ => continue,
            };

            let size_bytes = i64::try_from(entry.metadata()?.len()).unwrap_or(i64::MAX);
            backups.push(BackupListFileContract {
                filename,
                size_bytes,
            });
        }

        backups.sort_by(|left, right| right.filename.cmp(&left.filename));
        Ok(backups)
    }
}

pub fn build_backup_list_lookup_service(storage_path: &str) -> Arc<dyn BackupListLookupPort> {
    Arc::new(FsBackupListLookupService::new(PathBuf::from(storage_path)))
}

#[cfg(test)]
mod tests {
    use std::{env, fs, path::PathBuf};

    use uuid::Uuid;

    use super::{BackupListLookupPort, BackupListLookupRequest, FsBackupListLookupService};

    fn temp_storage_root() -> PathBuf {
        let root = env::temp_dir().join(format!("blackbox-backup-list-lookup-{}", Uuid::new_v4()));
        fs::create_dir_all(&root).expect("temp root should be creatable");
        root
    }

    #[tokio::test]
    async fn backup_list_lookup_service_returns_empty_when_dir_missing() {
        let storage_root = temp_storage_root();
        let service = FsBackupListLookupService::new(storage_root.clone());
        let user_id = Uuid::new_v4();

        let backups = service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
            .expect("lookup should succeed");

        assert!(backups.is_empty());
        fs::remove_dir_all(storage_root).expect("temp root should be removable");
    }

    #[tokio::test]
    async fn backup_list_lookup_service_reads_sorted_tarballs_only() {
        let storage_root = temp_storage_root();
        let user_id = Uuid::new_v4();
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        fs::create_dir_all(&backup_dir).expect("backup dir should be creatable");
        fs::write(backup_dir.join("2026-02-08.tar.gz"), vec![0_u8; 512])
            .expect("older backup should be writable");
        fs::write(backup_dir.join("ignore.txt"), b"ignore").expect("noise file should be writable");
        fs::write(backup_dir.join("2026-02-09.tar.gz"), vec![0_u8; 2_097_152])
            .expect("newer backup should be writable");

        let service = FsBackupListLookupService::new(storage_root.clone());
        let backups = service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
            .expect("lookup should succeed");

        assert_eq!(backups.len(), 2);
        assert_eq!(backups[0].filename, "2026-02-09.tar.gz");
        assert_eq!(backups[0].size_bytes, 2_097_152);
        assert_eq!(backups[1].filename, "2026-02-08.tar.gz");
        assert_eq!(backups[1].size_bytes, 512);

        fs::remove_dir_all(storage_root).expect("temp root should be removable");
    }
}
