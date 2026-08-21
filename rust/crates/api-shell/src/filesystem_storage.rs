use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
};

use uuid::Uuid;

use crate::media_storage_path::{
    MediaFileDeleteRequest, MediaFileError, delete_media_file, resolve_existing_media_storage_path,
    resolve_new_media_storage_path_for_write,
};

pub trait FilesystemStoragePort: Send + Sync {
    fn begin_write(&self, storage_key: &str) -> Result<StagedFilesystemWrite, MediaFileError>;
    fn resolve_read(&self, storage_key: &str) -> Result<Option<PathBuf>, MediaFileError>;
    fn delete(&self, storage_key: &str) -> Result<bool, MediaFileError>;
}

#[derive(Debug, Clone)]
pub struct LocalFilesystemStorage {
    root: PathBuf,
}

impl LocalFilesystemStorage {
    pub fn new(root: impl Into<PathBuf>) -> Self {
        Self { root: root.into() }
    }
}

impl FilesystemStoragePort for LocalFilesystemStorage {
    fn begin_write(&self, storage_key: &str) -> Result<StagedFilesystemWrite, MediaFileError> {
        let final_path = resolve_new_media_storage_path_for_write(&self.root, storage_key)?;
        let parent = final_path
            .parent()
            .ok_or(MediaFileError::InvalidStoragePath)?;
        for _ in 0..16 {
            let temp_path = parent.join(format!(
                ".blackbox-storage-write-{}.tmp",
                Uuid::new_v4().simple()
            ));
            match fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&temp_path)
            {
                Ok(file) => {
                    return Ok(StagedFilesystemWrite {
                        temp_path,
                        final_path,
                        file: Some(file),
                        committed: false,
                    });
                }
                Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => continue,
                Err(error) => return Err(MediaFileError::Io(error)),
            }
        }
        Err(MediaFileError::Io(std::io::Error::new(
            std::io::ErrorKind::AlreadyExists,
            "could not create unique staged storage file",
        )))
    }

    fn resolve_read(&self, storage_key: &str) -> Result<Option<PathBuf>, MediaFileError> {
        resolve_existing_media_storage_path(&self.root, storage_key)
    }

    fn delete(&self, storage_key: &str) -> Result<bool, MediaFileError> {
        delete_media_file(
            &self.root,
            &MediaFileDeleteRequest {
                storage_path: storage_key.to_string(),
            },
        )
        .map(|result| result.deleted)
    }
}

pub struct StagedFilesystemWrite {
    temp_path: PathBuf,
    final_path: PathBuf,
    file: Option<fs::File>,
    committed: bool,
}

impl StagedFilesystemWrite {
    pub fn write_chunk(&mut self, bytes: &[u8]) -> Result<(), MediaFileError> {
        self.file
            .as_mut()
            .ok_or(MediaFileError::InvalidStoragePath)?
            .write_all(bytes)
            .map_err(MediaFileError::Io)
    }

    pub fn commit(mut self) -> Result<(), MediaFileError> {
        let file = self.file.take().ok_or(MediaFileError::InvalidStoragePath)?;
        file.sync_all()?;
        drop(file);
        match fs::hard_link(&self.temp_path, &self.final_path) {
            Ok(()) => {}
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                return Err(MediaFileError::RefusingToOverwriteExistingFile);
            }
            Err(error) => return Err(MediaFileError::Io(error)),
        }
        fs::remove_file(&self.temp_path)?;
        if let Some(parent) = self.final_path.parent() {
            fs::File::open(parent)?.sync_all()?;
        }
        self.committed = true;
        Ok(())
    }
}

impl Drop for StagedFilesystemWrite {
    fn drop(&mut self) {
        if !self.committed {
            let _ = self.file.take();
            let _ = fs::remove_file(&self.temp_path);
        }
    }
}

pub fn storage_key_from_path(path: &Path) -> Result<&str, MediaFileError> {
    path.to_str().ok_or(MediaFileError::InvalidStoragePath)
}
