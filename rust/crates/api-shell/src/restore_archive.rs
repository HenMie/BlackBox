use std::{
    fs::File,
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

pub fn inspect_restore_archive(
    archive_path: impl AsRef<Path>,
) -> Result<RestoreArchiveInspection, RestoreArchiveInspectionError> {
    let file = File::open(archive_path.as_ref())
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    let decoder = GzDecoder::new(file);
    let mut archive = Archive::new(decoder);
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

    use super::{RestoreArchiveInspection, RestoreArchiveInspectionError, inspect_restore_archive};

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
}
