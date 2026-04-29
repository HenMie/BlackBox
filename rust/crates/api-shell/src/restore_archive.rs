use std::{
    fs::{self, File},
    io::Read,
    path::{Path, PathBuf},
};

use flate2::read::GzDecoder;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use tar::Archive;
use thiserror::Error;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArchiveInspection {
    pub data_json_tables: Vec<String>,
    pub upload_file_entries: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreUploadStageResult {
    pub staged_files: Vec<String>,
    pub replaced_existing_uploads: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum RestoreArchiveInspectionError {
    #[error("restore archive io error: {0}")]
    Io(String),
    #[error("restore archive json error: {0}")]
    Json(String),
    #[error("restore archive missing data.json")]
    MissingDataJson,
    #[error("restore archive data.json must be a JSON object")]
    DataJsonNotObject,
    #[error("unsafe restore upload archive path: {0}")]
    UnsafeUploadPath(String),
}

fn normalize_archive_path(path: &Path) -> String {
    path.to_string_lossy().replace('\\', "/")
}

fn validate_upload_archive_path(path: &str) -> Result<(), RestoreArchiveInspectionError> {
    let relative = path
        .strip_prefix("uploads/")
        .ok_or_else(|| RestoreArchiveInspectionError::UnsafeUploadPath(path.to_string()))?;
    if relative.is_empty()
        || relative.starts_with('/')
        || relative
            .split('/')
            .any(|segment| segment.is_empty() || segment == "." || segment == "..")
    {
        return Err(RestoreArchiveInspectionError::UnsafeUploadPath(
            path.to_string(),
        ));
    }
    Ok(())
}

fn open_restore_archive(
    archive_path: &Path,
) -> Result<Archive<GzDecoder<File>>, RestoreArchiveInspectionError> {
    let file = File::open(archive_path)
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    Ok(Archive::new(GzDecoder::new(file)))
}

pub fn inspect_restore_archive(
    archive_path: impl AsRef<Path>,
) -> Result<RestoreArchiveInspection, RestoreArchiveInspectionError> {
    let mut archive = open_restore_archive(archive_path.as_ref())?;
    let mut data_json: Option<Value> = None;
    let mut upload_file_entries = Vec::new();

    let entries = archive
        .entries()
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    for entry in entries {
        let mut entry = entry.map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        let entry_path: PathBuf = entry
            .path()
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?
            .into_owned();
        let normalized_path = normalize_archive_path(&entry_path);

        if normalized_path == "data.json" {
            let mut body = String::new();
            entry
                .read_to_string(&mut body)
                .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
            data_json = Some(
                serde_json::from_str(&body)
                    .map_err(|err| RestoreArchiveInspectionError::Json(err.to_string()))?,
            );
            continue;
        }

        if normalized_path.starts_with("uploads/") && entry.header().entry_type().is_file() {
            validate_upload_archive_path(&normalized_path)?;
            upload_file_entries.push(normalized_path);
        }
    }

    let data_json = data_json.ok_or(RestoreArchiveInspectionError::MissingDataJson)?;
    let object = data_json
        .as_object()
        .ok_or(RestoreArchiveInspectionError::DataJsonNotObject)?;
    let mut data_json_tables = object.keys().cloned().collect::<Vec<_>>();
    data_json_tables.sort();
    upload_file_entries.sort();

    Ok(RestoreArchiveInspection {
        data_json_tables,
        upload_file_entries,
    })
}

fn restore_uploads_from_backup(
    backup_dir: &Path,
    uploads_dir: &Path,
) -> Result<(), RestoreArchiveInspectionError> {
    if backup_dir.exists() && !uploads_dir.exists() {
        fs::rename(backup_dir, uploads_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    }
    Ok(())
}

pub fn stage_restore_upload_files(
    archive_path: impl AsRef<Path>,
    uploads_dir: impl AsRef<Path>,
    stage_dir: impl AsRef<Path>,
    backup_dir: impl AsRef<Path>,
) -> Result<RestoreUploadStageResult, RestoreArchiveInspectionError> {
    let archive_path = archive_path.as_ref();
    let uploads_dir = uploads_dir.as_ref();
    let stage_dir = stage_dir.as_ref();
    let backup_dir = backup_dir.as_ref();

    if stage_dir.exists() {
        fs::remove_dir_all(stage_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    }
    if backup_dir.exists() {
        fs::remove_dir_all(backup_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    }
    fs::create_dir_all(stage_dir)
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    let stage_root = stage_dir
        .canonicalize()
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;

    let mut archive = open_restore_archive(archive_path)?;
    let mut staged_files = Vec::new();
    let result = (|| {
        let entries = archive
            .entries()
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        for entry in entries {
            let mut entry =
                entry.map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
            let entry_path: PathBuf = entry
                .path()
                .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?
                .into_owned();
            let normalized_path = normalize_archive_path(&entry_path);
            if !normalized_path.starts_with("uploads/") || !entry.header().entry_type().is_file() {
                continue;
            }
            validate_upload_archive_path(&normalized_path)?;
            let relative_path = normalized_path.strip_prefix("uploads/").ok_or_else(|| {
                RestoreArchiveInspectionError::UnsafeUploadPath(normalized_path.clone())
            })?;
            let target = stage_root.join(relative_path);
            if !target.starts_with(&stage_root) {
                return Err(RestoreArchiveInspectionError::UnsafeUploadPath(
                    normalized_path,
                ));
            }
            if let Some(parent) = target.parent() {
                fs::create_dir_all(parent)
                    .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
            }
            entry
                .unpack(&target)
                .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
            staged_files.push(format!("uploads/{relative_path}"));
        }
        Ok::<(), RestoreArchiveInspectionError>(())
    })();

    if let Err(err) = result {
        let _ = fs::remove_dir_all(stage_dir);
        let _ = restore_uploads_from_backup(backup_dir, uploads_dir);
        return Err(err);
    }

    if staged_files.is_empty() {
        fs::remove_dir_all(stage_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        return Ok(RestoreUploadStageResult {
            staged_files,
            replaced_existing_uploads: false,
        });
    }

    staged_files.sort();
    let replaced_existing_uploads = uploads_dir.exists();
    if replaced_existing_uploads {
        fs::rename(uploads_dir, backup_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    }
    if let Err(err) = fs::rename(stage_dir, uploads_dir) {
        let _ = restore_uploads_from_backup(backup_dir, uploads_dir);
        return Err(RestoreArchiveInspectionError::Io(err.to_string()));
    }
    if backup_dir.exists() {
        fs::remove_dir_all(backup_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    }

    Ok(RestoreUploadStageResult {
        staged_files,
        replaced_existing_uploads,
    })
}

#[cfg(test)]
mod tests {
    use std::{
        fs::{self, File},
        io::Cursor,
    };

    use flate2::{Compression, write::GzEncoder};
    use serde_json::json;
    use tar::{Builder, Header};
    use uuid::Uuid;

    use super::{
        RestoreArchiveInspection, RestoreArchiveInspectionError, RestoreUploadStageResult,
        inspect_restore_archive, stage_restore_upload_files,
    };

    fn temp_archive_path(name: &str) -> std::path::PathBuf {
        let dir = std::env::temp_dir().join(format!("blackbox-restore-archive-{}", Uuid::new_v4()));
        fs::create_dir_all(&dir).expect("temp dir should exist");
        dir.join(name)
    }

    fn append_bytes(builder: &mut Builder<GzEncoder<File>>, path: &str, bytes: &[u8]) {
        let mut header = Header::new_gnu();
        header.set_size(bytes.len() as u64);
        header.set_mode(0o644);
        header.set_cksum();
        builder
            .append_data(&mut header, path, Cursor::new(bytes))
            .expect("entry should append");
    }

    fn write_archive(path: &std::path::Path, entries: &[(&str, Vec<u8>)]) {
        let file = File::create(path).expect("archive should create");
        let encoder = GzEncoder::new(file, Compression::default());
        let mut builder = Builder::new(encoder);
        for (entry_path, bytes) in entries {
            append_bytes(&mut builder, entry_path, bytes);
        }
        builder.finish().expect("tar should finish");
        builder
            .into_inner()
            .expect("encoder should finish")
            .finish()
            .expect("gzip should finish");
    }

    #[test]
    fn inspect_restore_archive_lists_data_tables_and_upload_files() {
        let path = temp_archive_path("ok.tar.gz");
        write_archive(
            &path,
            &[
                (
                    "data.json",
                    serde_json::to_vec(&json!({
                        "user": {"username": "demo"},
                        "ai_characters": [],
                        "media_assets": [],
                    }))
                    .expect("json bytes"),
                ),
                ("uploads/user/image.png", b"png".to_vec()),
            ],
        );

        let inspection = inspect_restore_archive(&path).expect("archive should inspect");

        assert_eq!(
            inspection,
            RestoreArchiveInspection {
                data_json_tables: vec![
                    "ai_characters".to_string(),
                    "media_assets".to_string(),
                    "user".to_string(),
                ],
                upload_file_entries: vec!["uploads/user/image.png".to_string()],
            }
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn inspect_restore_archive_rejects_missing_data_json() {
        let path = temp_archive_path("missing-data.tar.gz");
        write_archive(&path, &[("uploads/user/image.png", b"png".to_vec())]);

        let err = inspect_restore_archive(&path).expect_err("missing data.json should fail");

        assert_eq!(err, RestoreArchiveInspectionError::MissingDataJson);
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn inspect_restore_archive_rejects_unsafe_upload_paths() {
        let path = temp_archive_path("unsafe-upload.tar.gz");
        write_archive(
            &path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads\\..\\outside.txt", b"escape".to_vec()),
            ],
        );

        let err = inspect_restore_archive(&path).expect_err("unsafe upload should fail");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads/../outside.txt".to_string())
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn stage_restore_upload_files_replaces_existing_uploads_via_stage_dir() {
        let archive_path = temp_archive_path("stage-ok.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
                ("uploads/user/nested/file.txt", b"nested".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let result =
            stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
                .expect("uploads should stage");

        assert_eq!(
            result,
            RestoreUploadStageResult {
                staged_files: vec![
                    "uploads/user/image.png".to_string(),
                    "uploads/user/nested/file.txt".to_string(),
                ],
                replaced_existing_uploads: true,
            }
        );
        assert_eq!(
            fs::read(uploads_dir.join("user/image.png")).expect("new upload should exist"),
            b"new-image"
        );
        assert!(!uploads_dir.join("old.txt").exists());
        assert!(!stage_dir.exists());
        assert!(!backup_dir.exists());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn stage_restore_upload_files_removes_empty_stage_when_no_uploads_exist() {
        let archive_path = temp_archive_path("stage-empty.tar.gz");
        write_archive(&archive_path, &[("data.json", b"{}".to_vec())]);
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let result =
            stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
                .expect("no-upload archive should not replace");

        assert_eq!(
            result,
            RestoreUploadStageResult {
                staged_files: vec![],
                replaced_existing_uploads: false,
            }
        );
        assert!(!uploads_dir.exists());
        assert!(!stage_dir.exists());
        assert!(!backup_dir.exists());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn stage_restore_upload_files_rejects_unsafe_upload_before_swap() {
        let archive_path = temp_archive_path("stage-unsafe.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads\\..\\outside.txt", b"escape".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let err = stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
            .expect_err("unsafe upload should fail");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads/../outside.txt".to_string())
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert!(!stage_dir.exists());
        assert!(!backup_dir.exists());
        let _ = fs::remove_dir_all(root);
    }
}
