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
use uuid::Uuid;

const RESTORE_IMPORT_TABLES: &[&str] = &[
    "user_profiles",
    "prompt_templates",
    "prompt_schemes",
    "table_schemes",
    "table_fill_schemes",
    "ai_characters",
    "conversations",
    "media_assets",
    "sticker_packs",
    "ai_moments",
    "auto_fill_configs",
    "calendar_festival_preferences",
    "messages",
    "message_media",
    "stickers",
    "prompt_blocks",
    "table_fill_scheme_blocks",
    "ai_moment_media",
    "ai_moment_interactions",
    "memory_world_anchor",
    "memory_mental_state",
    "memory_characters",
    "memory_tasks",
    "memory_chat_summaries",
    "memory_events",
    "memory_visibility_config",
    "memory_audit_logs",
    "ai_diary_entries",
    "token_usage_ledger",
    "token_usage_daily",
    "user_provider_credentials",
    "user_model_profiles",
    "external_data_sources",
];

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

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreImportTableRows {
    pub table_name: String,
    pub row_count: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreImportPlan {
    pub table_rows: Vec<RestoreImportTableRows>,
    pub rebuild_character_ids: Vec<Uuid>,
    pub has_user_metadata: bool,
    pub has_user_profiles: bool,
    pub keep_existing_user_profiles: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArchivePreflight {
    pub data_json_tables: Vec<String>,
    pub upload_file_entries: Vec<String>,
    pub import_table_rows: Vec<RestoreImportTableRows>,
    pub rebuild_character_ids: Vec<Uuid>,
    pub has_user_metadata: bool,
    pub has_user_profiles: bool,
    pub keep_existing_user_profiles: bool,
    pub upload_stage_would_replace_existing: bool,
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
    #[error("restore archive table {0} must be a JSON array")]
    InvalidDataTableRows(String),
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

fn parse_data_json_object(
    data_json: Value,
) -> Result<serde_json::Map<String, Value>, RestoreArchiveInspectionError> {
    match data_json {
        Value::Object(data_json) => Ok(data_json),
        _ => Err(RestoreArchiveInspectionError::DataJsonNotObject),
    }
}

fn read_restore_data_json(archive_path: &Path) -> Result<Value, RestoreArchiveInspectionError> {
    let mut archive = open_restore_archive(archive_path)?;
    let entries = archive
        .entries()
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    for entry in entries {
        let mut entry = entry.map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        let entry_path: PathBuf = entry
            .path()
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?
            .into_owned();
        if normalize_archive_path(&entry_path) != "data.json" {
            continue;
        }
        let mut contents = String::new();
        entry
            .read_to_string(&mut contents)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        return serde_json::from_str(&contents)
            .map_err(|err| RestoreArchiveInspectionError::Json(err.to_string()));
    }
    Err(RestoreArchiveInspectionError::MissingDataJson)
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

    let object =
        parse_data_json_object(data_json.ok_or(RestoreArchiveInspectionError::MissingDataJson)?)?;
    let mut data_json_tables = object.keys().cloned().collect::<Vec<_>>();
    data_json_tables.sort();
    upload_file_entries.sort();

    Ok(RestoreArchiveInspection {
        data_json_tables,
        upload_file_entries,
    })
}

pub fn plan_restore_import_from_archive(
    archive_path: impl AsRef<Path>,
) -> Result<RestoreImportPlan, RestoreArchiveInspectionError> {
    let data_json = parse_data_json_object(read_restore_data_json(archive_path.as_ref())?)?;
    let mut table_rows = Vec::new();
    for table_name in RESTORE_IMPORT_TABLES {
        let Some(value) = data_json.get(*table_name) else {
            continue;
        };
        let Some(rows) = value.as_array() else {
            if value.is_null() {
                continue;
            }
            return Err(RestoreArchiveInspectionError::InvalidDataTableRows(
                (*table_name).to_string(),
            ));
        };
        if rows.is_empty() {
            continue;
        }
        table_rows.push(RestoreImportTableRows {
            table_name: (*table_name).to_string(),
            row_count: rows.len(),
        });
    }

    let rebuild_character_ids = data_json
        .get("ai_characters")
        .and_then(Value::as_array)
        .map(|rows| {
            rows.iter()
                .filter_map(Value::as_object)
                .filter_map(|row| row.get("id").and_then(Value::as_str))
                .filter_map(|raw_id| Uuid::parse_str(raw_id).ok())
                .collect::<Vec<_>>()
        })
        .unwrap_or_default();
    let has_user_profiles = data_json
        .get("user_profiles")
        .and_then(Value::as_array)
        .is_some_and(|rows| !rows.is_empty());

    Ok(RestoreImportPlan {
        table_rows,
        rebuild_character_ids,
        has_user_metadata: data_json.get("user").is_some_and(Value::is_object),
        has_user_profiles,
        keep_existing_user_profiles: !has_user_profiles,
    })
}

pub fn plan_restore_archive_preflight(
    archive_path: impl AsRef<Path>,
    uploads_dir: impl AsRef<Path>,
) -> Result<RestoreArchivePreflight, RestoreArchiveInspectionError> {
    let archive_path = archive_path.as_ref();
    let inspection = inspect_restore_archive(archive_path)?;
    let import_plan = plan_restore_import_from_archive(archive_path)?;

    Ok(RestoreArchivePreflight {
        data_json_tables: inspection.data_json_tables,
        upload_stage_would_replace_existing: !inspection.upload_file_entries.is_empty()
            && uploads_dir.as_ref().exists(),
        upload_file_entries: inspection.upload_file_entries,
        import_table_rows: import_plan.table_rows,
        rebuild_character_ids: import_plan.rebuild_character_ids,
        has_user_metadata: import_plan.has_user_metadata,
        has_user_profiles: import_plan.has_user_profiles,
        keep_existing_user_profiles: import_plan.keep_existing_user_profiles,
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
        RestoreArchiveInspection, RestoreArchiveInspectionError, RestoreArchivePreflight,
        RestoreImportPlan, RestoreImportTableRows, RestoreUploadStageResult,
        inspect_restore_archive, plan_restore_archive_preflight, plan_restore_import_from_archive,
        stage_restore_upload_files,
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
    fn plan_restore_import_from_archive_counts_tables_and_rebuild_ids() {
        let path = temp_archive_path("import-plan.tar.gz");
        let character_id = Uuid::new_v4();
        let data = serde_json::json!({
            "user": {"display_name": "Ada"},
            "user_profiles": [{"id": Uuid::new_v4().to_string()}],
            "messages": [{"id": Uuid::new_v4().to_string()}, {"id": Uuid::new_v4().to_string()}],
            "ai_characters": [
                {"id": character_id.to_string()},
                {"id": "not-a-uuid"},
                {"name": "missing id"},
                "not an object"
            ],
        });
        write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

        let plan = plan_restore_import_from_archive(&path).expect("import plan should parse");

        assert_eq!(
            plan,
            RestoreImportPlan {
                table_rows: vec![
                    RestoreImportTableRows {
                        table_name: "user_profiles".to_string(),
                        row_count: 1,
                    },
                    RestoreImportTableRows {
                        table_name: "ai_characters".to_string(),
                        row_count: 4,
                    },
                    RestoreImportTableRows {
                        table_name: "messages".to_string(),
                        row_count: 2,
                    },
                ],
                rebuild_character_ids: vec![character_id],
                has_user_metadata: true,
                has_user_profiles: true,
                keep_existing_user_profiles: false,
            }
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_from_archive_preserves_existing_profiles_when_missing() {
        let path = temp_archive_path("import-plan-keep-profiles.tar.gz");
        let data = serde_json::json!({
            "user": {"display_name": "Ada"},
            "messages": [{"id": Uuid::new_v4().to_string()}],
        });
        write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

        let plan = plan_restore_import_from_archive(&path).expect("import plan should parse");

        assert!(!plan.has_user_profiles);
        assert!(plan.keep_existing_user_profiles);
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_from_archive_rejects_non_array_import_table() {
        let path = temp_archive_path("import-plan-bad-table.tar.gz");
        write_archive(
            &path,
            &[(
                "data.json",
                serde_json::to_vec(&serde_json::json!({
                    "messages": {"id": Uuid::new_v4().to_string()}
                }))
                .unwrap(),
            )],
        );

        let err = plan_restore_import_from_archive(&path)
            .expect_err("non-array import table should fail");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::InvalidDataTableRows("messages".to_string())
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_archive_preflight_reports_upload_replace_without_mutating_uploads() {
        let path = temp_archive_path("preflight-replace.tar.gz");
        let character_id = Uuid::new_v4();
        write_archive(
            &path,
            &[
                (
                    "data.json",
                    serde_json::to_vec(&json!({
                        "user": {"display_name": "Ada"},
                        "ai_characters": [{"id": character_id.to_string()}],
                        "messages": [{"id": Uuid::new_v4().to_string()}],
                    }))
                    .expect("json bytes"),
                ),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");

        let preflight = plan_restore_archive_preflight(&path, &uploads_dir)
            .expect("preflight should parse archive without mutating uploads");

        assert_eq!(
            preflight,
            RestoreArchivePreflight {
                data_json_tables: vec![
                    "ai_characters".to_string(),
                    "messages".to_string(),
                    "user".to_string(),
                ],
                upload_file_entries: vec!["uploads/user/image.png".to_string()],
                import_table_rows: vec![
                    RestoreImportTableRows {
                        table_name: "ai_characters".to_string(),
                        row_count: 1,
                    },
                    RestoreImportTableRows {
                        table_name: "messages".to_string(),
                        row_count: 1,
                    },
                ],
                rebuild_character_ids: vec![character_id],
                has_user_metadata: true,
                has_user_profiles: false,
                keep_existing_user_profiles: true,
                upload_stage_would_replace_existing: true,
            }
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should remain"),
            b"old"
        );
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn plan_restore_archive_preflight_reports_no_upload_replace_when_archive_has_no_uploads() {
        let path = temp_archive_path("preflight-no-uploads.tar.gz");
        write_archive(
            &path,
            &[(
                "data.json",
                serde_json::to_vec(&json!({
                    "messages": [{"id": Uuid::new_v4().to_string()}],
                }))
                .expect("json bytes"),
            )],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");

        let preflight = plan_restore_archive_preflight(&path, &uploads_dir)
            .expect("preflight should parse archive");

        assert!(preflight.upload_file_entries.is_empty());
        assert!(!preflight.upload_stage_would_replace_existing);
        assert!(uploads_dir.exists());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn plan_restore_archive_preflight_rejects_unsafe_upload_without_mutating_uploads() {
        let path = temp_archive_path("preflight-unsafe.tar.gz");
        write_archive(
            &path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads\\..\\outside.txt", b"escape".to_vec()),
            ],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");

        let err = plan_restore_archive_preflight(&path, &uploads_dir)
            .expect_err("unsafe preflight should fail before mutation");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads/../outside.txt".to_string())
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        let _ = fs::remove_dir_all(root);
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
