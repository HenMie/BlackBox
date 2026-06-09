use std::{fs, io, path::PathBuf, sync::Arc};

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

fn backup_lookup_dir_exists_no_follow(path: &PathBuf) -> io::Result<bool> {
    match fs::symlink_metadata(path) {
        Ok(metadata) => Ok(metadata.file_type().is_dir()),
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(err) => Err(err),
    }
}

fn backup_lookup_parent_dirs_exist_no_follow(storage_root: &PathBuf) -> io::Result<bool> {
    if !backup_lookup_dir_exists_no_follow(storage_root)? {
        return Ok(false);
    }
    backup_lookup_dir_exists_no_follow(&storage_root.join("backups"))
}

#[async_trait]
impl BackupListLookupPort for FsBackupListLookupService {
    async fn load_backup_list(
        &self,
        request: &BackupListLookupRequest,
    ) -> Result<Vec<BackupListFileContract>, BackupListLookupError> {
        if !backup_lookup_parent_dirs_exist_no_follow(&self.storage_root)? {
            return Ok(vec![]);
        }
        let backup_dir = self.backup_dir(request.user_id);
        if !backup_lookup_dir_exists_no_follow(&backup_dir)? {
            return Ok(vec![]);
        }

        let mut backups = vec![];
        for entry in fs::read_dir(backup_dir)? {
            let entry = entry?;
            let path = entry.path();
            let metadata = fs::symlink_metadata(&path)?;
            if !metadata.file_type().is_file() {
                continue;
            }

            let filename = match path.file_name().and_then(|name| name.to_str()) {
                Some(filename) if filename.ends_with(".tar.gz") => filename.to_string(),
                _ => continue,
            };

            let size_bytes = i64::try_from(metadata.len()).unwrap_or(i64::MAX);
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
    #[cfg(unix)]
    async fn backup_list_lookup_service_treats_symlinked_user_dir_as_missing() {
        let storage_root = temp_storage_root();
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-list-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let backup_parent = storage_root.join("backups");
        let backup_dir = backup_parent.join(user_id.to_string());
        fs::create_dir_all(&outside_root).expect("outside backup target should be creatable");
        fs::write(outside_root.join("2026-02-09.tar.gz"), b"outside-backup")
            .expect("outside backup should be writable");
        fs::create_dir_all(&backup_parent).expect("backup parent should be creatable");
        std::os::unix::fs::symlink(&outside_root, &backup_dir)
            .expect("backup user dir symlink should be creatable");

        let service = FsBackupListLookupService::new(storage_root.clone());
        let backups = service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
            .expect("lookup should treat symlinked backup dir as missing");

        assert!(backups.is_empty());
        assert!(
            fs::symlink_metadata(&backup_dir)
                .expect("backup symlink should remain")
                .file_type()
                .is_symlink(),
            "lookup must not replace or follow a symlinked backup dir"
        );
        assert!(
            outside_root.join("2026-02-09.tar.gz").exists(),
            "lookup must not touch files behind a symlinked backup dir"
        );

        fs::remove_dir_all(storage_root).expect("temp root should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn backup_list_lookup_service_treats_symlinked_backup_parent_as_missing() {
        let storage_root = temp_storage_root();
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-list-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let outside_backup_dir = outside_root.join(user_id.to_string());
        let backup_parent = storage_root.join("backups");
        fs::create_dir_all(&outside_backup_dir)
            .expect("outside backup user dir should be creatable");
        fs::write(
            outside_backup_dir.join("2026-02-09.tar.gz"),
            b"outside-backup",
        )
        .expect("outside backup should be writable");
        std::os::unix::fs::symlink(&outside_root, &backup_parent)
            .expect("backup parent symlink should be creatable");

        let service = FsBackupListLookupService::new(storage_root.clone());
        let backups = service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
            .expect("lookup should treat symlinked backup parent as missing");

        assert!(backups.is_empty());
        assert!(
            fs::symlink_metadata(&backup_parent)
                .expect("backup parent symlink should remain")
                .file_type()
                .is_symlink(),
            "lookup must not replace or follow a symlinked backup parent"
        );
        assert!(
            outside_backup_dir.join("2026-02-09.tar.gz").exists(),
            "lookup must not touch files behind a symlinked backup parent"
        );

        fs::remove_dir_all(storage_root).expect("temp root should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn backup_list_lookup_service_treats_symlinked_storage_root_as_missing() {
        let storage_root = env::temp_dir().join(format!(
            "blackbox-backup-list-root-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-list-root-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let outside_backup_dir = outside_root.join("backups").join(user_id.to_string());
        fs::create_dir_all(&outside_backup_dir)
            .expect("outside backup user dir should be creatable");
        fs::write(
            outside_backup_dir.join("2026-02-09.tar.gz"),
            b"outside-backup",
        )
        .expect("outside backup should be writable");
        std::os::unix::fs::symlink(&outside_root, &storage_root)
            .expect("storage root symlink should be creatable");

        let service = FsBackupListLookupService::new(storage_root.clone());
        let backups = service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
            .expect("lookup should treat symlinked storage root as missing");

        assert!(backups.is_empty());
        assert!(
            fs::symlink_metadata(&storage_root)
                .expect("storage root symlink should remain")
                .file_type()
                .is_symlink(),
            "lookup must not replace or follow a symlinked storage root"
        );
        assert!(
            outside_backup_dir.join("2026-02-09.tar.gz").exists(),
            "lookup must not touch files behind a symlinked storage root"
        );

        fs::remove_file(storage_root).expect("storage root symlink should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn backup_list_lookup_service_ignores_symlinked_tarball_leaf() {
        let storage_root = temp_storage_root();
        let outside_root = env::temp_dir().join(format!(
            "blackbox-backup-list-leaf-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user_id = Uuid::new_v4();
        let backup_dir = storage_root.join("backups").join(user_id.to_string());
        fs::create_dir_all(&backup_dir).expect("backup dir should be creatable");
        fs::create_dir_all(&outside_root).expect("outside root should be creatable");
        let outside_backup = outside_root.join("outside.tar.gz");
        fs::write(&outside_backup, vec![0_u8; 1024]).expect("outside backup should be writable");
        let symlink_leaf = backup_dir.join("2026-02-10.tar.gz");
        std::os::unix::fs::symlink(&outside_backup, &symlink_leaf)
            .expect("backup tarball leaf symlink should be creatable");
        fs::write(backup_dir.join("2026-02-09.tar.gz"), vec![0_u8; 512])
            .expect("real backup should be writable");

        let service = FsBackupListLookupService::new(storage_root.clone());
        let backups = service
            .load_backup_list(&BackupListLookupRequest { user_id })
            .await
            .expect("lookup should skip symlinked tarball leaf");

        assert_eq!(backups.len(), 1);
        assert_eq!(backups[0].filename, "2026-02-09.tar.gz");
        assert_eq!(backups[0].size_bytes, 512);
        assert!(
            fs::symlink_metadata(&symlink_leaf)
                .expect("backup symlink should remain")
                .file_type()
                .is_symlink(),
            "lookup must not remove or follow a symlinked tarball leaf"
        );
        assert!(outside_backup.exists());

        fs::remove_dir_all(storage_root).expect("temp root should be removable");
        fs::remove_dir_all(outside_root).expect("outside root should be removable");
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
