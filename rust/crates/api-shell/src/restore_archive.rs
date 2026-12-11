use std::{
    collections::{BTreeMap, BTreeSet, HashMap, HashSet},
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    path::{Path, PathBuf},
};
#[cfg(unix)]
use std::{ffi::CString, os::unix::ffi::OsStrExt};

use flate2::read::GzDecoder;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use tar::Archive;
use thiserror::Error;
use uuid::Uuid;

use crate::media_storage_path::media_relative_storage_path_is_safe;
use crate::media_upload::validate_media_upload_same_user_storage_path;

pub const CHAT_BACKUP_FORMAT_VERSION: i64 = 1;
pub const MAX_ARCHIVE_ENTRIES: usize = 10_000;
pub const MAX_DECOMPRESSED_DATA_JSON_BYTES: u64 = 100 * 1024 * 1024;
pub const MAX_DECOMPRESSED_BANK_ARCHIVE_BYTES: u64 = 100 * 1024 * 1024;
pub const MAX_DECOMPRESSED_UPLOAD_FILE_BYTES: u64 = 50 * 1024 * 1024;
pub const MAX_DECOMPRESSED_ARCHIVE_TOTAL_BYTES: u64 = 512 * 1024 * 1024;

const ARCHIVE_STREAM_LIMIT_SENTINEL: &str = "restore archive decompressed stream exceeded limit";

#[derive(Debug, Clone, Copy)]
struct RestoreArchiveLimits {
    max_entries: usize,
    max_data_json_bytes: u64,
    max_bank_archive_bytes: u64,
    max_upload_file_bytes: u64,
    max_total_bytes: u64,
}

impl Default for RestoreArchiveLimits {
    fn default() -> Self {
        Self {
            max_entries: MAX_ARCHIVE_ENTRIES,
            max_data_json_bytes: MAX_DECOMPRESSED_DATA_JSON_BYTES,
            max_bank_archive_bytes: MAX_DECOMPRESSED_BANK_ARCHIVE_BYTES,
            max_upload_file_bytes: MAX_DECOMPRESSED_UPLOAD_FILE_BYTES,
            max_total_bytes: MAX_DECOMPRESSED_ARCHIVE_TOTAL_BYTES,
        }
    }
}

impl RestoreArchiveLimits {
    fn max_raw_stream_bytes(&self) -> u64 {
        // Allow tar header and 512-byte block padding overhead on top of entry payload caps,
        // while still capping raw gzip decompression against PAX/trailing-data bombs.
        const MAX_TAR_OVERHEAD_PER_ENTRY: u64 = 4096;
        const TAR_EOF_OVERHEAD: u64 = 4096;
        self.max_total_bytes
            .saturating_add((self.max_entries as u64).saturating_mul(MAX_TAR_OVERHEAD_PER_ENTRY))
            .saturating_add(TAR_EOF_OVERHEAD)
    }
}

struct BoundedGzipReader<R> {
    inner: R,
    bytes_read: u64,
    max_bytes: u64,
}

impl<R> BoundedGzipReader<R> {
    fn new(inner: R, max_bytes: u64) -> Self {
        Self {
            inner,
            bytes_read: 0,
            max_bytes,
        }
    }
}

impl<R: Read> Read for BoundedGzipReader<R> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        if buf.is_empty() {
            return Ok(0);
        }
        let remaining = self.max_bytes.saturating_sub(self.bytes_read);
        let to_read = (buf.len() as u64).min(remaining.saturating_add(1)) as usize;
        let read = self.inner.read(&mut buf[..to_read])?;
        self.bytes_read = self.bytes_read.saturating_add(read as u64);
        if self.bytes_read > self.max_bytes {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                format!("{ARCHIVE_STREAM_LIMIT_SENTINEL} ({} bytes)", self.max_bytes),
            ));
        }
        Ok(read)
    }
}

const RESTORE_IMPORT_TABLES: &[&str] = &[
    "user_profiles",
    "prompt_templates",
    "prompt_schemes",
    "ai_characters",
    "conversations",
    "media_assets",
    "sticker_packs",
    "ai_moments",
    "calendar_festival_preferences",
    "calendar_anniversaries",
    "chat_messages",
    "chat_message_assets",
    "stickers",
    "prompt_blocks",
    "ai_moment_media",
    "ai_moment_interactions",
    "ai_diary_entries",
    "token_usage_ledger",
    "token_usage_daily",
    "user_provider_credentials",
    "user_model_profiles",
    "external_data_sources",
];

const RESTORE_INTERNAL_FOREIGN_KEYS: &[(&str, &str, &str)] = &[
    ("conversations", "character_id", "ai_characters"),
    ("ai_moments", "character_id", "ai_characters"),
    (
        "calendar_festival_preferences",
        "character_id",
        "ai_characters",
    ),
    ("calendar_anniversaries", "character_id", "ai_characters"),
    ("ai_diary_entries", "character_id", "ai_characters"),
    ("chat_messages", "conversation_id", "conversations"),
    ("chat_message_assets", "message_id", "chat_messages"),
    ("chat_message_assets", "media_asset_id", "media_assets"),
    ("stickers", "pack_id", "sticker_packs"),
    ("stickers", "media_asset_id", "media_assets"),
    ("prompt_blocks", "template_id", "prompt_templates"),
    ("ai_moment_media", "moment_id", "ai_moments"),
    ("ai_moment_media", "media_asset_id", "media_assets"),
    ("ai_moment_interactions", "moment_id", "ai_moments"),
];

const RESTORE_OPTIONAL_INTERNAL_FOREIGN_KEYS: &[(&str, &str, &str)] = &[
    ("conversations", "active_message_id", "chat_messages"),
    ("chat_messages", "parent_id", "chat_messages"),
    ("token_usage_ledger", "conversation_id", "conversations"),
    ("ai_characters", "prompt_template_id", "prompt_templates"),
    ("ai_characters", "diary_template_id", "prompt_templates"),
    ("ai_characters", "moment_template_id", "prompt_templates"),
    ("ai_characters", "chat_scheme_id", "prompt_schemes"),
    ("ai_characters", "diary_scheme_id", "prompt_schemes"),
    ("ai_characters", "moment_scheme_id", "prompt_schemes"),
    ("prompt_schemes", "template_id", "prompt_templates"),
];

const RESTORABLE_USER_FIELDS: &[&str] = &["timezone", "username"];
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArchiveInspection {
    pub data_json_tables: Vec<String>,
    pub upload_file_entries: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArchivePayload {
    pub data_json: Value,
    pub upload_file_entries: Vec<String>,
    pub hindsight_bank_archives: Vec<RestoreHindsightBankArchive>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreHindsightBankArchive {
    pub character_id: Uuid,
    pub archive: Vec<u8>,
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
pub struct RestoreStickerTagMigrationPlan {
    pub row_id: Option<String>,
    pub planned_tags: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreImportNormalizationPlan {
    pub restorable_user_metadata_fields: Vec<String>,
    pub sticker_legacy_field_cleanup_rows: usize,
    pub sticker_tag_migrations: Vec<RestoreStickerTagMigrationPlan>,
    pub ai_character_profile_fields_to_clear: usize,
    pub conversation_rows_needing_default_profile: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreImportPlan {
    pub table_rows: Vec<RestoreImportTableRows>,
    pub rebuild_character_ids: Vec<Uuid>,
    pub has_user_metadata: bool,
    pub has_user_profiles: bool,
    pub keep_existing_user_profiles: bool,
    pub normalization: RestoreImportNormalizationPlan,
    #[serde(skip)]
    pub(crate) model_preset_ids: BTreeSet<Uuid>,
    #[serde(skip)]
    pub(crate) retained_user_profile_ids: BTreeSet<Uuid>,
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
    pub normalization: RestoreImportNormalizationPlan,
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
    #[error("restore upload stage paths must be distinct")]
    StagePathAlias,
    #[error("unsafe restore upload archive path: {0}")]
    UnsafeUploadPath(String),
    #[error("duplicate restore upload archive path: {0}")]
    DuplicateUploadPath(String),
    #[error("restore archive table {0} must be a JSON array")]
    InvalidDataTableRows(String),
    #[error("invalid restore message graph: {0}")]
    InvalidMessageGraph(String),
    #[error("invalid restore import graph: {0}")]
    InvalidImportGraph(String),
    #[error("restore archive limit exceeded: {0}")]
    ArchiveLimitExceeded(String),
}

fn normalize_archive_path(path: &Path) -> String {
    path.to_string_lossy().replace('\\', "/")
}

fn reject_raw_backslash_upload_archive_path(
    raw_path: &str,
    normalized_path: &str,
) -> Result<(), RestoreArchiveInspectionError> {
    if normalized_path.starts_with("uploads/") && raw_path.contains('\\') {
        return Err(RestoreArchiveInspectionError::UnsafeUploadPath(
            raw_path.to_string(),
        ));
    }
    Ok(())
}

fn validate_upload_archive_path(path: &str) -> Result<(), RestoreArchiveInspectionError> {
    let relative = path
        .strip_prefix("uploads/")
        .ok_or_else(|| RestoreArchiveInspectionError::UnsafeUploadPath(path.to_string()))?;
    if relative.is_empty()
        || relative.starts_with('/')
        || path.contains('\\')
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

fn push_unique_upload_file_entry(
    upload_file_entries: &mut Vec<String>,
    seen_upload_file_entries: &mut BTreeSet<String>,
    normalized_path: String,
) -> Result<(), RestoreArchiveInspectionError> {
    validate_upload_archive_path(&normalized_path)?;
    if !seen_upload_file_entries.insert(normalized_path.clone()) {
        return Err(RestoreArchiveInspectionError::DuplicateUploadPath(
            normalized_path,
        ));
    }
    upload_file_entries.push(normalized_path);
    Ok(())
}

fn map_archive_io_error(err: io::Error) -> RestoreArchiveInspectionError {
    let message = err.to_string();
    if message.contains(ARCHIVE_STREAM_LIMIT_SENTINEL) {
        RestoreArchiveInspectionError::ArchiveLimitExceeded(message)
    } else {
        RestoreArchiveInspectionError::Io(message)
    }
}

fn read_bounded<R: Read>(
    reader: R,
    max_bytes: u64,
    label: &str,
) -> Result<Vec<u8>, RestoreArchiveInspectionError> {
    let mut limited = reader.take(max_bytes.saturating_add(1));
    let mut buf = Vec::new();
    limited
        .read_to_end(&mut buf)
        .map_err(map_archive_io_error)?;
    if (buf.len() as u64) > max_bytes {
        return Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(
            format!("{label} exceeds maximum decompressed size of {max_bytes} bytes"),
        ));
    }
    Ok(buf)
}

fn read_bounded_string<R: Read>(
    reader: R,
    max_bytes: u64,
    label: &str,
) -> Result<String, RestoreArchiveInspectionError> {
    let bytes = read_bounded(reader, max_bytes, label)?;
    String::from_utf8(bytes).map_err(|err| {
        RestoreArchiveInspectionError::Io(format!("{label} is not valid UTF-8: {err}"))
    })
}

fn copy_bounded<R: Read, W: Write>(
    reader: R,
    writer: &mut W,
    max_bytes: u64,
    label: &str,
) -> Result<u64, RestoreArchiveInspectionError> {
    let mut limited = reader.take(max_bytes.saturating_add(1));
    let copied = io::copy(&mut limited, writer).map_err(map_archive_io_error)?;
    if copied > max_bytes {
        return Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(
            format!("{label} exceeds maximum decompressed size of {max_bytes} bytes"),
        ));
    }
    Ok(copied)
}

fn increment_archive_entry_count(
    entry_count: &mut usize,
    max_entries: usize,
) -> Result<(), RestoreArchiveInspectionError> {
    *entry_count = entry_count.saturating_add(1);
    if *entry_count > max_entries {
        return Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(
            format!("archive entry count exceeds maximum of {max_entries} entries"),
        ));
    }
    Ok(())
}

fn check_entry_and_total_decompressed_size(
    declared_size: u64,
    max_entry_bytes: Option<u64>,
    total_decompressed_bytes: u64,
    max_total_bytes: u64,
    label: &str,
) -> Result<u64, RestoreArchiveInspectionError> {
    if let Some(max_entry_bytes) = max_entry_bytes
        && declared_size > max_entry_bytes
    {
        return Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(
            format!("{label} exceeds maximum decompressed size of {max_entry_bytes} bytes"),
        ));
    }
    let next_total = total_decompressed_bytes
        .checked_add(declared_size)
        .ok_or_else(|| {
            RestoreArchiveInspectionError::ArchiveLimitExceeded(format!(
                "archive total decompressed size exceeds maximum of {max_total_bytes} bytes"
            ))
        })?;
    if next_total > max_total_bytes {
        return Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(
            format!("archive total decompressed size exceeds maximum of {max_total_bytes} bytes"),
        ));
    }
    Ok(max_total_bytes - total_decompressed_bytes)
}

fn open_restore_archive_with_limits(
    archive_path: &Path,
    limits: RestoreArchiveLimits,
) -> Result<Archive<BoundedGzipReader<GzDecoder<File>>>, RestoreArchiveInspectionError> {
    if let Some(parent) = archive_path.parent()
        && fs::symlink_metadata(parent).is_ok_and(|metadata| metadata.file_type().is_symlink())
    {
        return Err(RestoreArchiveInspectionError::Io(
            "restore archive path parent must not be a symlink".to_string(),
        ));
    }

    match fs::symlink_metadata(archive_path) {
        Ok(metadata) if metadata.file_type().is_file() => {}
        Ok(_) => {
            return Err(RestoreArchiveInspectionError::Io(
                "restore archive path must be a regular file".to_string(),
            ));
        }
        Err(err) => return Err(RestoreArchiveInspectionError::Io(err.to_string())),
    }
    let file = File::open(archive_path)
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    Ok(Archive::new(BoundedGzipReader::new(
        GzDecoder::new(file),
        limits.max_raw_stream_bytes(),
    )))
}

fn parse_data_json_object(
    data_json: Value,
) -> Result<serde_json::Map<String, Value>, RestoreArchiveInspectionError> {
    match data_json {
        Value::Object(data_json) => Ok(data_json),
        _ => Err(RestoreArchiveInspectionError::DataJsonNotObject),
    }
}

fn import_table_rows<'a>(
    data_json: &'a serde_json::Map<String, Value>,
    table_name: &str,
) -> Result<Option<&'a Vec<Value>>, RestoreArchiveInspectionError> {
    match data_json.get(table_name) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::Array(rows)) if rows.is_empty() => Ok(None),
        Some(Value::Array(rows)) => Ok(Some(rows)),
        Some(_) => Err(RestoreArchiveInspectionError::InvalidDataTableRows(
            table_name.to_string(),
        )),
    }
}

fn required_restore_uuid(
    row: &serde_json::Map<String, Value>,
    table_name: &str,
    field_name: &str,
) -> Result<Uuid, RestoreArchiveInspectionError> {
    row.get(field_name)
        .and_then(Value::as_str)
        .and_then(|value| Uuid::parse_str(value).ok())
        .filter(|value| !value.is_nil())
        .ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                "{table_name}.{field_name} must be a UUID"
            ))
        })
}

fn validate_restore_message_role(
    row: &serde_json::Map<String, Value>,
) -> Result<(), RestoreArchiveInspectionError> {
    match row.get("role").and_then(Value::as_str) {
        Some("user" | "assistant" | "system") => Ok(()),
        _ => Err(RestoreArchiveInspectionError::InvalidMessageGraph(
            "chat_messages.role must be 'user', 'assistant', or 'system'".to_string(),
        )),
    }
}

fn validate_restore_message_payload(
    row: &serde_json::Map<String, Value>,
) -> Result<(), RestoreArchiveInspectionError> {
    let parts_valid = row
        .get("parts")
        .and_then(Value::as_array)
        .is_some_and(|parts| parts.iter().all(Value::is_object));
    if !parts_valid {
        return Err(RestoreArchiveInspectionError::InvalidMessageGraph(
            "chat_messages.parts must be an array of objects".to_string(),
        ));
    }
    if !matches!(
        row.get("status").and_then(Value::as_str),
        Some("complete" | "running" | "cancelled" | "error" | "incomplete")
    ) {
        return Err(RestoreArchiveInspectionError::InvalidMessageGraph(
            "chat_messages.status is invalid".to_string(),
        ));
    }
    if row.get("format_version").and_then(Value::as_i64) != Some(CHAT_BACKUP_FORMAT_VERSION) {
        return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
            "chat_messages.format_version must be {CHAT_BACKUP_FORMAT_VERSION}"
        )));
    }
    if !row.get("metadata").is_some_and(Value::is_object) {
        return Err(RestoreArchiveInspectionError::InvalidMessageGraph(
            "chat_messages.metadata must be a JSON object".to_string(),
        ));
    }
    Ok(())
}

fn validate_restore_message_parent_chains(
    message_parents: &HashMap<Uuid, Option<Uuid>>,
) -> Result<(), RestoreArchiveInspectionError> {
    let mut resolved = HashSet::new();
    for start_id in message_parents.keys().copied() {
        if resolved.contains(&start_id) {
            continue;
        }
        let mut path = HashSet::new();
        let mut current_id = Some(start_id);
        while let Some(message_id) = current_id {
            if resolved.contains(&message_id) {
                break;
            }
            if !path.insert(message_id) {
                return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                    "message parent graph contains a cycle at {message_id}"
                )));
            }
            current_id = message_parents[&message_id];
        }
        resolved.extend(path);
    }
    Ok(())
}

fn validate_restore_message_graph(
    data_json: &serde_json::Map<String, Value>,
) -> Result<(), RestoreArchiveInspectionError> {
    if data_json.get("chat_format_version").and_then(Value::as_i64)
        != Some(CHAT_BACKUP_FORMAT_VERSION)
    {
        return Err(RestoreArchiveInspectionError::InvalidMessageGraph(
            "unsupported chat backup format; convert legacy archives with the explicit legacy importer before restoring".to_string(),
        ));
    }
    let mut conversation_ids = BTreeSet::new();
    let mut conversation_heads = BTreeMap::new();
    for row in import_table_rows(data_json, "conversations")?
        .into_iter()
        .flatten()
    {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidMessageGraph(
                "conversations rows must be JSON objects".to_string(),
            )
        })?;
        let conversation_id = required_restore_uuid(row, "conversations", "id")?;
        if !conversation_ids.insert(conversation_id) {
            return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                "duplicate conversation id: {conversation_id}"
            )));
        }
        let head_id = match row.get("active_message_id") {
            None | Some(Value::Null) => None,
            Some(_) => Some(required_restore_uuid(
                row,
                "conversations",
                "active_message_id",
            )?),
        };
        conversation_heads.insert(conversation_id, head_id);
    }

    let message_rows = import_table_rows(data_json, "chat_messages")?;
    let mut message_conversations = BTreeMap::new();
    let mut message_parents = HashMap::new();
    for row in message_rows.into_iter().flatten() {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidMessageGraph(
                "chat_messages rows must be JSON objects".to_string(),
            )
        })?;
        let message_id = required_restore_uuid(row, "chat_messages", "id")?;
        let conversation_id = required_restore_uuid(row, "chat_messages", "conversation_id")?;
        if !conversation_ids.contains(&conversation_id) {
            return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                "message {message_id} references a conversation outside the archive"
            )));
        }
        if message_conversations
            .insert(message_id, conversation_id)
            .is_some()
        {
            return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                "duplicate message id: {message_id}"
            )));
        }
    }

    for row in message_rows.into_iter().flatten() {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidMessageGraph(
                "chat_messages rows must be JSON objects".to_string(),
            )
        })?;
        let message_id = required_restore_uuid(row, "chat_messages", "id")?;
        let parent_id = match row.get("parent_id") {
            None | Some(Value::Null) => None,
            Some(_) => {
                let parent_id = required_restore_uuid(row, "chat_messages", "parent_id")?;
                let Some(parent_conversation_id) = message_conversations.get(&parent_id) else {
                    return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                        "message {message_id} references a parent outside the archive"
                    )));
                };
                if Some(parent_conversation_id) != message_conversations.get(&message_id) {
                    return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                        "message {message_id} references a parent from another conversation"
                    )));
                }
                Some(parent_id)
            }
        };
        message_parents.insert(message_id, parent_id);
    }

    validate_restore_message_parent_chains(&message_parents)?;

    for row in message_rows.into_iter().flatten() {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidMessageGraph(
                "chat_messages rows must be JSON objects".to_string(),
            )
        })?;
        validate_restore_message_role(row)?;
        validate_restore_message_payload(row)?;
    }

    for (conversation_id, head_id) in conversation_heads {
        let Some(head_id) = head_id else {
            continue;
        };
        if message_conversations.get(&head_id) != Some(&conversation_id) {
            return Err(RestoreArchiveInspectionError::InvalidMessageGraph(format!(
                "conversation {conversation_id} has an invalid active_message_id"
            )));
        }
    }

    Ok(())
}

fn required_import_graph_uuid(
    row: &serde_json::Map<String, Value>,
    table_name: &str,
    field_name: &str,
) -> Result<Uuid, RestoreArchiveInspectionError> {
    row.get(field_name)
        .and_then(Value::as_str)
        .and_then(|value| Uuid::parse_str(value).ok())
        .filter(|value| !value.is_nil())
        .ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidImportGraph(format!(
                "{table_name}.{field_name} must be a UUID"
            ))
        })
}

fn restore_table_ids(
    data_json: &serde_json::Map<String, Value>,
    table_name: &str,
) -> Result<BTreeSet<Uuid>, RestoreArchiveInspectionError> {
    let mut result = BTreeSet::new();
    for row in import_table_rows(data_json, table_name)?
        .into_iter()
        .flatten()
    {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidImportGraph(format!(
                "{table_name} rows must be JSON objects"
            ))
        })?;
        let row_id = required_import_graph_uuid(row, table_name, "id")?;
        if !result.insert(row_id) {
            return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
                "duplicate {table_name} id: {row_id}"
            )));
        }
    }
    Ok(result)
}

fn validate_restore_internal_foreign_keys(
    data_json: &serde_json::Map<String, Value>,
) -> Result<(), RestoreArchiveInspectionError> {
    fn validate_rules(
        data_json: &serde_json::Map<String, Value>,
        rules: &[(&str, &str, &str)],
        optional: bool,
    ) -> Result<(), RestoreArchiveInspectionError> {
        for &(child_table, field_name, parent_table) in rules {
            let Some(child_rows) = import_table_rows(data_json, child_table)? else {
                continue;
            };
            restore_table_ids(data_json, child_table)?;
            let parent_ids = restore_table_ids(data_json, parent_table)?;
            for row in child_rows {
                let row = row.as_object().ok_or_else(|| {
                    RestoreArchiveInspectionError::InvalidImportGraph(format!(
                        "{child_table} rows must be JSON objects"
                    ))
                })?;
                let row_id = required_import_graph_uuid(row, child_table, "id")?;
                if optional && row.get(field_name).is_none_or(Value::is_null) {
                    continue;
                }
                let reference_id = required_import_graph_uuid(row, child_table, field_name)?;
                if !parent_ids.contains(&reference_id) {
                    return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
                        "{child_table} {row_id} references {parent_table} outside the archive"
                    )));
                }
            }
        }
        Ok(())
    }

    restore_table_ids(data_json, "ai_characters")?;
    validate_rules(data_json, RESTORE_INTERNAL_FOREIGN_KEYS, false)?;
    validate_rules(data_json, RESTORE_OPTIONAL_INTERNAL_FOREIGN_KEYS, true)
}

fn restore_model_preset_reference_ids(
    data_json: &serde_json::Map<String, Value>,
) -> Result<BTreeSet<Uuid>, RestoreArchiveInspectionError> {
    let mut preset_ids = BTreeSet::new();
    for table_name in ["prompt_templates", "prompt_schemes"] {
        for row in import_table_rows(data_json, table_name)?
            .into_iter()
            .flatten()
        {
            let row = row.as_object().ok_or_else(|| {
                RestoreArchiveInspectionError::InvalidImportGraph(format!(
                    "{table_name} rows must be JSON objects"
                ))
            })?;
            if row.get("model_preset_id").is_none_or(Value::is_null) {
                continue;
            }
            preset_ids.insert(required_import_graph_uuid(
                row,
                table_name,
                "model_preset_id",
            )?);
        }
    }

    for row in import_table_rows(data_json, "user_model_profiles")?
        .into_iter()
        .flatten()
    {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidImportGraph(
                "user_model_profiles rows must be JSON objects".to_string(),
            )
        })?;
        preset_ids.insert(required_import_graph_uuid(
            row,
            "user_model_profiles",
            "model_preset_id",
        )?);
    }
    Ok(preset_ids)
}

fn restore_retained_user_profile_reference_ids(
    data_json: &serde_json::Map<String, Value>,
) -> Result<BTreeSet<Uuid>, RestoreArchiveInspectionError> {
    let archived_profile_ids = restore_table_ids(data_json, "user_profiles")?;
    let mut referenced_profile_ids = BTreeSet::new();
    for row in import_table_rows(data_json, "conversations")?
        .into_iter()
        .flatten()
    {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidImportGraph(
                "conversations rows must be JSON objects".to_string(),
            )
        })?;
        if !row.get("user_profile_id").is_some_and(json_value_is_truthy) {
            continue;
        }
        let profile_id = required_import_graph_uuid(row, "conversations", "user_profile_id")?;
        if !archived_profile_ids.is_empty() && !archived_profile_ids.contains(&profile_id) {
            let conversation_id = required_import_graph_uuid(row, "conversations", "id")?;
            return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
                "conversations {conversation_id} references user_profiles outside the archive"
            )));
        }
        referenced_profile_ids.insert(profile_id);
    }

    if archived_profile_ids.is_empty() {
        Ok(referenced_profile_ids)
    } else {
        Ok(BTreeSet::new())
    }
}

fn json_value_is_truthy(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(value) => *value,
        Value::Number(value) => {
            value.as_i64().is_some_and(|number| number != 0)
                || value.as_u64().is_some_and(|number| number != 0)
                || value.as_f64().is_some_and(|number| number != 0.0)
        }
        Value::String(value) => !value.is_empty(),
        Value::Array(value) => !value.is_empty(),
        Value::Object(value) => !value.is_empty(),
    }
}

fn plan_sticker_tag_migrations(rows: &[Value]) -> Vec<RestoreStickerTagMigrationPlan> {
    rows.iter()
        .filter_map(Value::as_object)
        .filter(|row| row.contains_key("label") && !row.contains_key("tags"))
        .map(|row| {
            let parts = ["label", "trigger_keywords", "emotion_tags"]
                .iter()
                .filter_map(|field| row.get(*field).and_then(Value::as_str))
                .filter(|value| !value.is_empty())
                .collect::<Vec<_>>();
            RestoreStickerTagMigrationPlan {
                row_id: row.get("id").and_then(Value::as_str).map(str::to_string),
                planned_tags: parts.join(", "),
            }
        })
        .collect()
}

fn plan_restore_import_normalization(
    data_json: &serde_json::Map<String, Value>,
) -> Result<RestoreImportNormalizationPlan, RestoreArchiveInspectionError> {
    let restorable_user_metadata_fields = data_json
        .get("user")
        .and_then(Value::as_object)
        .map(|user| {
            RESTORABLE_USER_FIELDS
                .iter()
                .filter(|field| {
                    user.get(**field)
                        .and_then(Value::as_str)
                        .is_some_and(|value| !value.trim().is_empty())
                })
                .map(|field| (*field).to_string())
                .collect::<Vec<_>>()
        })
        .unwrap_or_default();

    let sticker_rows = import_table_rows(data_json, "stickers")?;
    let sticker_legacy_field_cleanup_rows = sticker_rows
        .map(|rows| {
            rows.iter()
                .filter_map(Value::as_object)
                .filter(|row| {
                    ["label", "trigger_keywords", "emotion_tags"]
                        .iter()
                        .any(|field| row.contains_key(*field))
                })
                .count()
        })
        .unwrap_or_default();
    let sticker_tag_migrations = sticker_rows
        .map(|rows| plan_sticker_tag_migrations(rows))
        .unwrap_or_default();

    let ai_character_profile_fields_to_clear = import_table_rows(data_json, "ai_characters")?
        .map(|rows| {
            rows.iter()
                .filter_map(Value::as_object)
                .map(|row| {
                    usize::from(row.contains_key("user_profile_id"))
                        + usize::from(row.contains_key("diary_profile_id"))
                })
                .sum()
        })
        .unwrap_or_default();

    let conversation_rows_needing_default_profile = import_table_rows(data_json, "conversations")?
        .map(|rows| {
            rows.iter()
                .filter_map(Value::as_object)
                .filter(|row| !row.get("user_profile_id").is_some_and(json_value_is_truthy))
                .count()
        })
        .unwrap_or_default();

    Ok(RestoreImportNormalizationPlan {
        restorable_user_metadata_fields,
        sticker_legacy_field_cleanup_rows,
        sticker_tag_migrations,
        ai_character_profile_fields_to_clear,
        conversation_rows_needing_default_profile,
    })
}

pub fn inspect_restore_archive(
    archive_path: impl AsRef<Path>,
) -> Result<RestoreArchiveInspection, RestoreArchiveInspectionError> {
    inspect_restore_archive_with_limits(archive_path.as_ref(), RestoreArchiveLimits::default())
}

fn inspect_restore_archive_with_limits(
    archive_path: &Path,
    limits: RestoreArchiveLimits,
) -> Result<RestoreArchiveInspection, RestoreArchiveInspectionError> {
    let mut archive = open_restore_archive_with_limits(archive_path, limits)?;
    let mut data_json: Option<Value> = None;
    let mut upload_file_entries = Vec::new();
    let mut seen_upload_file_entries = BTreeSet::new();
    let mut entry_count = 0usize;
    let mut total_decompressed_bytes = 0u64;

    let entries = archive.entries().map_err(map_archive_io_error)?;
    for entry in entries {
        increment_archive_entry_count(&mut entry_count, limits.max_entries)?;
        let mut entry = entry.map_err(map_archive_io_error)?;
        let entry_path: PathBuf = entry.path().map_err(map_archive_io_error)?.into_owned();
        let raw_path = entry_path.to_string_lossy();
        let normalized_path = normalize_archive_path(&entry_path);
        reject_raw_backslash_upload_archive_path(&raw_path, &normalized_path)?;
        let is_file = entry.header().entry_type().is_file();
        let declared_size = entry.size();

        if normalized_path == "data.json" {
            if is_file {
                let remaining_total = check_entry_and_total_decompressed_size(
                    declared_size,
                    Some(limits.max_data_json_bytes),
                    total_decompressed_bytes,
                    limits.max_total_bytes,
                    "data.json",
                )?;
                let effective_max = limits.max_data_json_bytes.min(remaining_total);
                let body = read_bounded_string(&mut entry, effective_max, "data.json")?;
                total_decompressed_bytes =
                    total_decompressed_bytes.saturating_add(body.len() as u64);
                data_json = Some(
                    serde_json::from_str(&body)
                        .map_err(|err| RestoreArchiveInspectionError::Json(err.to_string()))?,
                );
            } else {
                check_entry_and_total_decompressed_size(
                    declared_size,
                    None,
                    total_decompressed_bytes,
                    limits.max_total_bytes,
                    &normalized_path,
                )?;
                total_decompressed_bytes = total_decompressed_bytes.saturating_add(declared_size);
            }
            continue;
        }

        if normalized_path.starts_with("uploads/") && is_file {
            check_entry_and_total_decompressed_size(
                declared_size,
                Some(limits.max_upload_file_bytes),
                total_decompressed_bytes,
                limits.max_total_bytes,
                &normalized_path,
            )?;
            total_decompressed_bytes = total_decompressed_bytes.saturating_add(declared_size);
            push_unique_upload_file_entry(
                &mut upload_file_entries,
                &mut seen_upload_file_entries,
                normalized_path,
            )?;
            continue;
        }

        let category_limit = if normalized_path == "hindsight/manifest.json" && is_file {
            Some(limits.max_data_json_bytes)
        } else if normalized_path.starts_with("hindsight/banks/") && is_file {
            Some(limits.max_bank_archive_bytes)
        } else {
            None
        };
        check_entry_and_total_decompressed_size(
            declared_size,
            category_limit,
            total_decompressed_bytes,
            limits.max_total_bytes,
            &normalized_path,
        )?;
        total_decompressed_bytes = total_decompressed_bytes.saturating_add(declared_size);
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

pub fn read_restore_archive_payload(
    archive_path: impl AsRef<Path>,
) -> Result<RestoreArchivePayload, RestoreArchiveInspectionError> {
    read_restore_archive_payload_with_limits(archive_path.as_ref(), RestoreArchiveLimits::default())
}

fn read_restore_archive_payload_with_limits(
    archive_path: &Path,
    limits: RestoreArchiveLimits,
) -> Result<RestoreArchivePayload, RestoreArchiveInspectionError> {
    let mut archive = open_restore_archive_with_limits(archive_path, limits)?;
    let mut data_json: Option<Value> = None;
    let mut upload_file_entries = Vec::new();
    let mut seen_upload_file_entries = BTreeSet::new();
    let mut hindsight_manifest: Option<Value> = None;
    let mut hindsight_archives = BTreeMap::<String, Vec<u8>>::new();
    let mut entry_count = 0usize;
    let mut total_decompressed_bytes = 0u64;

    let entries = archive.entries().map_err(map_archive_io_error)?;
    for entry in entries {
        increment_archive_entry_count(&mut entry_count, limits.max_entries)?;
        let mut entry = entry.map_err(map_archive_io_error)?;
        let entry_path: PathBuf = entry.path().map_err(map_archive_io_error)?.into_owned();
        let raw_path = entry_path.to_string_lossy();
        let normalized_path = normalize_archive_path(&entry_path);
        reject_raw_backslash_upload_archive_path(&raw_path, &normalized_path)?;
        let is_file = entry.header().entry_type().is_file();
        let declared_size = entry.size();

        if normalized_path == "data.json" {
            if is_file {
                let remaining_total = check_entry_and_total_decompressed_size(
                    declared_size,
                    Some(limits.max_data_json_bytes),
                    total_decompressed_bytes,
                    limits.max_total_bytes,
                    "data.json",
                )?;
                let effective_max = limits.max_data_json_bytes.min(remaining_total);
                let body = read_bounded_string(&mut entry, effective_max, "data.json")?;
                total_decompressed_bytes =
                    total_decompressed_bytes.saturating_add(body.len() as u64);
                data_json = Some(
                    serde_json::from_str(&body)
                        .map_err(|err| RestoreArchiveInspectionError::Json(err.to_string()))?,
                );
            } else {
                check_entry_and_total_decompressed_size(
                    declared_size,
                    None,
                    total_decompressed_bytes,
                    limits.max_total_bytes,
                    &normalized_path,
                )?;
                total_decompressed_bytes = total_decompressed_bytes.saturating_add(declared_size);
            }
            continue;
        }

        if normalized_path == "hindsight/manifest.json" && is_file {
            let remaining_total = check_entry_and_total_decompressed_size(
                declared_size,
                Some(limits.max_data_json_bytes),
                total_decompressed_bytes,
                limits.max_total_bytes,
                "hindsight/manifest.json",
            )?;
            let effective_max = limits.max_data_json_bytes.min(remaining_total);
            let body = read_bounded_string(&mut entry, effective_max, "hindsight/manifest.json")?;
            total_decompressed_bytes = total_decompressed_bytes.saturating_add(body.len() as u64);
            hindsight_manifest = Some(
                serde_json::from_str(&body)
                    .map_err(|err| RestoreArchiveInspectionError::Json(err.to_string()))?,
            );
            continue;
        }

        if normalized_path.starts_with("hindsight/banks/") && is_file {
            if !normalized_path.ends_with(".zip")
                || normalized_path
                    .split('/')
                    .any(|segment| segment.is_empty() || segment == "." || segment == "..")
            {
                return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
                    "invalid Hindsight archive path {normalized_path}"
                )));
            }
            let remaining_total = check_entry_and_total_decompressed_size(
                declared_size,
                Some(limits.max_bank_archive_bytes),
                total_decompressed_bytes,
                limits.max_total_bytes,
                &normalized_path,
            )?;
            let effective_max = limits.max_bank_archive_bytes.min(remaining_total);
            let body = read_bounded(&mut entry, effective_max, &normalized_path)?;
            total_decompressed_bytes = total_decompressed_bytes.saturating_add(body.len() as u64);
            if body.is_empty()
                || hindsight_archives
                    .insert(normalized_path.clone(), body)
                    .is_some()
            {
                return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
                    "invalid or duplicate Hindsight archive {normalized_path}"
                )));
            }
            continue;
        }

        if normalized_path.starts_with("uploads/") && is_file {
            check_entry_and_total_decompressed_size(
                declared_size,
                Some(limits.max_upload_file_bytes),
                total_decompressed_bytes,
                limits.max_total_bytes,
                &normalized_path,
            )?;
            total_decompressed_bytes = total_decompressed_bytes.saturating_add(declared_size);
            push_unique_upload_file_entry(
                &mut upload_file_entries,
                &mut seen_upload_file_entries,
                normalized_path,
            )?;
            continue;
        }

        check_entry_and_total_decompressed_size(
            declared_size,
            None,
            total_decompressed_bytes,
            limits.max_total_bytes,
            &normalized_path,
        )?;
        total_decompressed_bytes = total_decompressed_bytes.saturating_add(declared_size);
    }

    let data_json = data_json.ok_or(RestoreArchiveInspectionError::MissingDataJson)?;
    parse_data_json_object(data_json.clone())?;
    upload_file_entries.sort();

    let mut hindsight_bank_archives = Vec::new();
    if let Some(manifest) = hindsight_manifest {
        let banks = manifest
            .get("banks")
            .and_then(Value::as_array)
            .ok_or_else(|| {
                RestoreArchiveInspectionError::InvalidImportGraph(
                    "Hindsight manifest is missing banks".to_string(),
                )
            })?;
        let mut seen_characters = BTreeSet::new();
        for bank in banks {
            let character_id = bank
                .get("character_id")
                .and_then(Value::as_str)
                .and_then(|value| Uuid::parse_str(value).ok())
                .filter(|value| !value.is_nil())
                .ok_or_else(|| {
                    RestoreArchiveInspectionError::InvalidImportGraph(
                        "Hindsight manifest contains an invalid character_id".to_string(),
                    )
                })?;
            if !seen_characters.insert(character_id) {
                return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
                    "Hindsight manifest repeats character {character_id}"
                )));
            }
            let archive_path = bank
                .get("archive")
                .and_then(Value::as_str)
                .filter(|path| *path == format!("hindsight/banks/{character_id}.zip"))
                .ok_or_else(|| {
                    RestoreArchiveInspectionError::InvalidImportGraph(format!(
                        "Hindsight manifest has an invalid archive path for {character_id}"
                    ))
                })?;
            let archive = hindsight_archives.remove(archive_path).ok_or_else(|| {
                RestoreArchiveInspectionError::InvalidImportGraph(format!(
                    "Hindsight archive is missing for character {character_id}"
                ))
            })?;
            hindsight_bank_archives.push(RestoreHindsightBankArchive {
                character_id,
                archive,
            });
        }
        if !hindsight_archives.is_empty() {
            return Err(RestoreArchiveInspectionError::InvalidImportGraph(
                "backup contains Hindsight archives absent from the manifest".to_string(),
            ));
        }
    } else if !hindsight_archives.is_empty() {
        return Err(RestoreArchiveInspectionError::InvalidImportGraph(
            "backup contains Hindsight archives without a manifest".to_string(),
        ));
    }

    Ok(RestoreArchivePayload {
        data_json,
        upload_file_entries,
        hindsight_bank_archives,
    })
}

fn validate_restore_media_storage_key_shape(
    storage_key: &str,
) -> Result<Uuid, RestoreArchiveInspectionError> {
    if storage_key.is_empty()
        || storage_key.trim() != storage_key
        || storage_key.contains('\\')
        || storage_key.chars().any(char::is_control)
        || !media_relative_storage_path_is_safe(storage_key)
    {
        return Err(RestoreArchiveInspectionError::InvalidImportGraph(
            "media_assets.storage_key must be a valid uploads/<user_id>/<YYYY>/<MM>/<filename> path"
                .to_string(),
        ));
    }

    let parts: Vec<&str> = storage_key.split('/').collect();
    let owner_id = parts
        .get(1)
        .and_then(|segment| Uuid::parse_str(segment).ok())
        .filter(|id| !id.is_nil() && id.to_string() == parts[1]);
    let valid_shape = parts.len() == 5
        && parts[0] == "uploads"
        && owner_id.is_some()
        && parts[2].len() == 4
        && parts[2].chars().all(|ch| ch.is_ascii_digit())
        && parts[3].len() == 2
        && parts[3].chars().all(|ch| ch.is_ascii_digit())
        && parts[3]
            .parse::<u8>()
            .is_ok_and(|month| (1..=12).contains(&month))
        && !parts[4].is_empty()
        && parts[4].trim() == parts[4]
        && !matches!(parts[4], "." | "..");

    let Some(owner_id) = owner_id.filter(|_| valid_shape) else {
        return Err(RestoreArchiveInspectionError::InvalidImportGraph(
            "media_assets.storage_key must be a valid uploads/<user_id>/<YYYY>/<MM>/<filename> path"
                .to_string(),
        ));
    };

    Ok(owner_id)
}

pub(crate) fn validate_restore_media_storage_key(
    user_id: Uuid,
    storage_key: &str,
) -> Result<(), RestoreArchiveInspectionError> {
    if user_id.is_nil() {
        return Err(RestoreArchiveInspectionError::InvalidImportGraph(
            "restore target user_id must not be nil".to_string(),
        ));
    }
    let owner_id = validate_restore_media_storage_key_shape(storage_key)?;
    if owner_id != user_id
        || validate_media_upload_same_user_storage_path(user_id, storage_key).is_err()
    {
        return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
            "media_assets.storage_key must belong to target user {user_id}"
        )));
    }
    Ok(())
}

fn validate_restore_media_assets(
    data_json: &serde_json::Map<String, Value>,
) -> Result<(), RestoreArchiveInspectionError> {
    let Some(rows) = import_table_rows(data_json, "media_assets")? else {
        return Ok(());
    };
    let mut expected_archive_user_id = data_json
        .get("user")
        .and_then(Value::as_object)
        .and_then(|user| user.get("id"))
        .and_then(Value::as_str)
        .and_then(|raw| Uuid::parse_str(raw).ok())
        .filter(|id| !id.is_nil());

    for row in rows {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidImportGraph(
                "media_assets rows must be JSON objects".to_string(),
            )
        })?;
        let storage_key = row
            .get("storage_key")
            .and_then(Value::as_str)
            .ok_or_else(|| {
                RestoreArchiveInspectionError::InvalidImportGraph(
                    "media_assets.storage_key must be a string".to_string(),
                )
            })?;
        let owner_id = validate_restore_media_storage_key_shape(storage_key)?;
        match expected_archive_user_id {
            Some(expected_user_id) if owner_id != expected_user_id => {
                return Err(RestoreArchiveInspectionError::InvalidImportGraph(format!(
                    "media_assets.storage_key does not match archive user {expected_user_id}"
                )));
            }
            None => {
                expected_archive_user_id = Some(owner_id);
            }
            Some(_) => {}
        }
    }
    Ok(())
}

pub(crate) fn validate_restore_media_assets_for_user(
    data_json: &serde_json::Map<String, Value>,
    user_id: Uuid,
) -> Result<(), RestoreArchiveInspectionError> {
    let Some(rows) = import_table_rows(data_json, "media_assets")? else {
        return Ok(());
    };
    for row in rows {
        let row = row.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidImportGraph(
                "media_assets rows must be JSON objects".to_string(),
            )
        })?;
        let storage_key = row
            .get("storage_key")
            .and_then(Value::as_str)
            .ok_or_else(|| {
                RestoreArchiveInspectionError::InvalidImportGraph(
                    "media_assets.storage_key must be a string".to_string(),
                )
            })?;
        validate_restore_media_storage_key(user_id, storage_key)?;
    }
    Ok(())
}

pub(crate) fn plan_restore_import_from_data_json(
    data_json: &serde_json::Map<String, Value>,
) -> Result<RestoreImportPlan, RestoreArchiveInspectionError> {
    validate_restore_message_graph(data_json)?;
    validate_restore_internal_foreign_keys(data_json)?;
    validate_restore_media_assets(data_json)?;
    let model_preset_ids = restore_model_preset_reference_ids(data_json)?;
    let retained_user_profile_ids = restore_retained_user_profile_reference_ids(data_json)?;
    let mut table_rows = Vec::new();
    for table_name in RESTORE_IMPORT_TABLES {
        let Some(rows) = import_table_rows(data_json, table_name)? else {
            continue;
        };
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
        normalization: plan_restore_import_normalization(data_json)?,
        model_preset_ids,
        retained_user_profile_ids,
    })
}

pub fn plan_restore_import_from_archive(
    archive_path: impl AsRef<Path>,
) -> Result<RestoreImportPlan, RestoreArchiveInspectionError> {
    let payload = read_restore_archive_payload(archive_path)?;
    let data_json = payload
        .data_json
        .as_object()
        .ok_or(RestoreArchiveInspectionError::DataJsonNotObject)?;
    plan_restore_import_from_data_json(data_json)
}

fn restore_uploads_root_exists_no_follow(
    uploads_dir: &Path,
) -> Result<bool, RestoreArchiveInspectionError> {
    match fs::symlink_metadata(uploads_dir) {
        Ok(metadata) => Ok(metadata.file_type().is_dir()),
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => Ok(false),
        Err(err) => Err(RestoreArchiveInspectionError::Io(err.to_string())),
    }
}

pub fn plan_restore_archive_preflight(
    archive_path: impl AsRef<Path>,
    uploads_dir: impl AsRef<Path>,
) -> Result<RestoreArchivePreflight, RestoreArchiveInspectionError> {
    let archive_path = archive_path.as_ref();
    let uploads_dir = uploads_dir.as_ref();
    let inspection = inspect_restore_archive(archive_path)?;
    let import_plan = plan_restore_import_from_archive(archive_path)?;
    let uploads_root_exists = restore_uploads_root_exists_no_follow(uploads_dir)?;

    Ok(RestoreArchivePreflight {
        data_json_tables: inspection.data_json_tables,
        upload_stage_would_replace_existing: !inspection.upload_file_entries.is_empty()
            && uploads_root_exists,
        upload_file_entries: inspection.upload_file_entries,
        import_table_rows: import_plan.table_rows,
        rebuild_character_ids: import_plan.rebuild_character_ids,
        has_user_metadata: import_plan.has_user_metadata,
        has_user_profiles: import_plan.has_user_profiles,
        keep_existing_user_profiles: import_plan.keep_existing_user_profiles,
        normalization: import_plan.normalization,
    })
}
fn restore_uploads_from_backup(
    backup_dir: &Path,
    uploads_dir: &Path,
) -> Result<(), RestoreArchiveInspectionError> {
    if backup_dir.exists() && !uploads_dir.exists() {
        rename_restore_path_no_replace(backup_dir, uploads_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    }
    Ok(())
}

fn rename_restore_path_no_replace(source: &Path, target: &Path) -> std::io::Result<()> {
    rename_restore_path_no_replace_platform(source, target)
}

#[cfg(any(target_os = "macos", target_os = "ios"))]
fn rename_restore_path_no_replace_platform(source: &Path, target: &Path) -> std::io::Result<()> {
    const RENAME_EXCL: std::os::raw::c_uint = 0x00000004;

    unsafe extern "C" {
        fn renamex_np(
            old: *const std::os::raw::c_char,
            new: *const std::os::raw::c_char,
            flags: std::os::raw::c_uint,
        ) -> std::os::raw::c_int;
    }

    let source = restore_path_to_cstring(source)?;
    let target = restore_path_to_cstring(target)?;
    // SAFETY: The C strings are NUL-terminated and live for this call. RENAME_EXCL
    // makes the platform rename fail instead of replacing a destination that
    // appears after restore staging preflight.
    let result = unsafe { renamex_np(source.as_ptr(), target.as_ptr(), RENAME_EXCL) };
    if result == 0 {
        Ok(())
    } else {
        Err(std::io::Error::last_os_error())
    }
}

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
fn rename_restore_path_no_replace_platform(source: &Path, target: &Path) -> std::io::Result<()> {
    rename_restore_path_no_replace_linux(source, target, 316)
}

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
fn rename_restore_path_no_replace_platform(source: &Path, target: &Path) -> std::io::Result<()> {
    rename_restore_path_no_replace_linux(source, target, 276)
}

#[cfg(all(
    target_os = "linux",
    not(any(target_arch = "x86_64", target_arch = "aarch64"))
))]
fn rename_restore_path_no_replace_platform(source: &Path, target: &Path) -> std::io::Result<()> {
    rename_restore_path_no_replace_prechecked_fallback(source, target)
}

#[cfg(target_os = "linux")]
fn rename_restore_path_no_replace_linux(
    source: &Path,
    target: &Path,
    syscall_number: std::os::raw::c_long,
) -> std::io::Result<()> {
    const AT_FDCWD: std::os::raw::c_int = -100;
    const RENAME_NOREPLACE: std::os::raw::c_uint = 1;

    unsafe extern "C" {
        fn syscall(num: std::os::raw::c_long, ...) -> std::os::raw::c_long;
    }

    let source = restore_path_to_cstring(source)?;
    let target = restore_path_to_cstring(target)?;
    // SAFETY: The C strings are NUL-terminated and live for this syscall. The
    // renameat2 RENAME_NOREPLACE flag preserves an existing destination leaf.
    let result = unsafe {
        syscall(
            syscall_number,
            AT_FDCWD,
            source.as_ptr(),
            AT_FDCWD,
            target.as_ptr(),
            RENAME_NOREPLACE,
        )
    };
    if result == 0 {
        Ok(())
    } else {
        Err(std::io::Error::last_os_error())
    }
}

#[cfg(unix)]
fn restore_path_to_cstring(path: &Path) -> std::io::Result<CString> {
    CString::new(path.as_os_str().as_bytes()).map_err(|_| {
        std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "restore path contains an interior NUL byte",
        )
    })
}

#[cfg(not(any(target_os = "macos", target_os = "ios", target_os = "linux")))]
fn rename_restore_path_no_replace_platform(source: &Path, target: &Path) -> std::io::Result<()> {
    rename_restore_path_no_replace_prechecked_fallback(source, target)
}

#[cfg(any(
    not(any(target_os = "macos", target_os = "ios", target_os = "linux")),
    all(
        target_os = "linux",
        not(any(target_arch = "x86_64", target_arch = "aarch64"))
    )
))]
fn rename_restore_path_no_replace_prechecked_fallback(
    source: &Path,
    target: &Path,
) -> std::io::Result<()> {
    match fs::symlink_metadata(target) {
        Ok(_) => {
            return Err(std::io::Error::new(
                std::io::ErrorKind::AlreadyExists,
                "restore move target already exists",
            ));
        }
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {}
        Err(err) => return Err(err),
    }
    fs::rename(source, target)
}

fn paths_are_equal(left: &Path, right: &Path) -> bool {
    left == right
        || (left.exists()
            && right.exists()
            && matches!(
                (fs::canonicalize(left), fs::canonicalize(right)),
                (Ok(left), Ok(right)) if left == right
            ))
}

fn restore_stage_guard_root(paths: &[&Path]) -> Option<PathBuf> {
    let first = paths.first()?;
    first
        .ancestors()
        .filter(|candidate| !candidate.as_os_str().is_empty())
        .find(|candidate| paths.iter().all(|path| path.starts_with(candidate)))
        .map(Path::to_path_buf)
}

fn reject_restore_stage_path_symlink(
    path: &Path,
    guard_root: Option<&Path>,
) -> Result<(), RestoreArchiveInspectionError> {
    if let Some(guard_root) = guard_root {
        for candidate in path
            .ancestors()
            .filter(|candidate| !candidate.as_os_str().is_empty())
        {
            match fs::symlink_metadata(candidate) {
                Ok(metadata) if metadata.file_type().is_symlink() => {
                    return Err(RestoreArchiveInspectionError::StagePathAlias);
                }
                Ok(_) => {}
                Err(err) if err.kind() == std::io::ErrorKind::NotFound => {}
                Err(err) => return Err(RestoreArchiveInspectionError::Io(err.to_string())),
            }
            if candidate == guard_root {
                return Ok(());
            }
        }
        return Err(RestoreArchiveInspectionError::StagePathAlias);
    }

    let mut current = path.to_path_buf();
    loop {
        match fs::symlink_metadata(&current) {
            Ok(metadata) => {
                if metadata.file_type().is_symlink() {
                    return Err(RestoreArchiveInspectionError::StagePathAlias);
                }
                break;
            }
            Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
                if !current.pop() {
                    break;
                }
            }
            Err(err) => return Err(RestoreArchiveInspectionError::Io(err.to_string())),
        }
    }
    Ok(())
}

pub fn stage_restore_upload_files(
    archive_path: impl AsRef<Path>,
    uploads_dir: impl AsRef<Path>,
    stage_dir: impl AsRef<Path>,
    backup_dir: impl AsRef<Path>,
) -> Result<RestoreUploadStageResult, RestoreArchiveInspectionError> {
    stage_restore_upload_files_with_limits(
        archive_path.as_ref(),
        uploads_dir.as_ref(),
        stage_dir.as_ref(),
        backup_dir.as_ref(),
        RestoreArchiveLimits::default(),
    )
}

fn stage_restore_upload_files_with_limits(
    archive_path: &Path,
    uploads_dir: &Path,
    stage_dir: &Path,
    backup_dir: &Path,
    limits: RestoreArchiveLimits,
) -> Result<RestoreUploadStageResult, RestoreArchiveInspectionError> {
    let inspection = inspect_restore_archive_with_limits(archive_path, limits)?;

    if paths_are_equal(uploads_dir, stage_dir)
        || paths_are_equal(uploads_dir, backup_dir)
        || paths_are_equal(stage_dir, backup_dir)
    {
        return Err(RestoreArchiveInspectionError::StagePathAlias);
    }

    let stage_guard_root = restore_stage_guard_root(&[uploads_dir, stage_dir, backup_dir]);
    reject_restore_stage_path_symlink(uploads_dir, stage_guard_root.as_deref())?;
    reject_restore_stage_path_symlink(stage_dir, stage_guard_root.as_deref())?;
    reject_restore_stage_path_symlink(backup_dir, stage_guard_root.as_deref())?;

    if inspection.upload_file_entries.is_empty() {
        return Ok(RestoreUploadStageResult {
            staged_files: vec![],
            replaced_existing_uploads: false,
        });
    }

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

    let mut archive = open_restore_archive_with_limits(archive_path, limits)?;
    let mut staged_files = Vec::new();
    let mut seen_upload_file_entries = BTreeSet::new();
    let mut entry_count = 0usize;
    let mut total_decompressed_bytes = 0u64;
    let result = (|| {
        let entries = archive.entries().map_err(map_archive_io_error)?;
        for entry in entries {
            increment_archive_entry_count(&mut entry_count, limits.max_entries)?;
            let mut entry = entry.map_err(map_archive_io_error)?;
            let entry_path: PathBuf = entry.path().map_err(map_archive_io_error)?.into_owned();
            let raw_path = entry_path.to_string_lossy();
            let normalized_path = normalize_archive_path(&entry_path);
            reject_raw_backslash_upload_archive_path(&raw_path, &normalized_path)?;
            let is_file = entry.header().entry_type().is_file();
            let declared_size = entry.size();
            if !normalized_path.starts_with("uploads/") || !is_file {
                check_entry_and_total_decompressed_size(
                    declared_size,
                    None,
                    total_decompressed_bytes,
                    limits.max_total_bytes,
                    &normalized_path,
                )?;
                total_decompressed_bytes = total_decompressed_bytes.saturating_add(declared_size);
                continue;
            }
            validate_upload_archive_path(&normalized_path)?;
            if !seen_upload_file_entries.insert(normalized_path.clone()) {
                return Err(RestoreArchiveInspectionError::DuplicateUploadPath(
                    normalized_path,
                ));
            }
            let remaining_total = check_entry_and_total_decompressed_size(
                declared_size,
                Some(limits.max_upload_file_bytes),
                total_decompressed_bytes,
                limits.max_total_bytes,
                &normalized_path,
            )?;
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
            let mut output = OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&target)
                .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
            let effective_max = limits.max_upload_file_bytes.min(remaining_total);
            let written = copy_bounded(&mut entry, &mut output, effective_max, &normalized_path)?;
            total_decompressed_bytes = total_decompressed_bytes.saturating_add(written);
            staged_files.push(format!("uploads/{relative_path}"));
        }
        Ok::<(), RestoreArchiveInspectionError>(())
    })();

    if let Err(err) = result {
        let _ = fs::remove_dir_all(stage_dir);
        let _ = restore_uploads_from_backup(backup_dir, uploads_dir);
        return Err(err);
    }

    staged_files.sort();
    let replaced_existing_uploads = uploads_dir.exists();
    if replaced_existing_uploads {
        rename_restore_path_no_replace(uploads_dir, backup_dir)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    }
    if let Err(err) = rename_restore_path_no_replace(stage_dir, uploads_dir) {
        let _ = restore_uploads_from_backup(backup_dir, uploads_dir);
        return Err(RestoreArchiveInspectionError::Io(err.to_string()));
    }
    if backup_dir.exists() {
        let _ = fs::remove_dir_all(backup_dir);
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
        io::{self, Cursor, Write},
        path::{Path, PathBuf},
    };

    use flate2::{Compression, read::GzDecoder, write::GzEncoder};
    use serde_json::json;
    use tar::{Builder as TarBuilder, Header as TarHeader};
    use uuid::Uuid;

    use super::{
        CHAT_BACKUP_FORMAT_VERSION, MAX_ARCHIVE_ENTRIES, RestoreArchiveInspectionError,
        RestoreArchiveLimits, copy_bounded, inspect_restore_archive,
        inspect_restore_archive_with_limits, plan_restore_import_from_data_json, read_bounded,
        read_restore_archive_payload, read_restore_archive_payload_with_limits,
        stage_restore_upload_files, stage_restore_upload_files_with_limits,
        validate_restore_media_assets_for_user, validate_restore_media_storage_key,
    };

    struct TempTestDir(PathBuf);

    impl TempTestDir {
        fn new(prefix: &str) -> Self {
            let dir = std::env::temp_dir().join(format!("blackbox-{prefix}-{}", Uuid::new_v4()));
            fs::create_dir_all(&dir).expect("create temp test dir");
            Self(dir)
        }

        fn path(&self) -> &Path {
            &self.0
        }
    }

    impl Drop for TempTestDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn write_tar_gz_entries(archive_path: &Path, entries: &[(&str, &[u8])]) {
        let file = File::create(archive_path).expect("create test archive");
        let encoder = GzEncoder::new(file, Compression::fast());
        let mut tar = TarBuilder::new(encoder);
        for (name, bytes) in entries {
            let mut header = TarHeader::new_gnu();
            header.set_size(bytes.len() as u64);
            header.set_mode(0o644);
            header.set_cksum();
            tar.append_data(&mut header, name, Cursor::new(bytes))
                .expect("append tar entry");
        }
        tar.finish().expect("finish tar");
        let encoder = tar.into_inner().expect("unwrap gz encoder");
        encoder.finish().expect("finish gz stream");
    }

    fn base_archive_with_media(
        archive_user_id: Uuid,
        storage_key: serde_json::Value,
    ) -> serde_json::Map<String, serde_json::Value> {
        let asset_id = Uuid::parse_str("00000000-0000-0000-0000-000000000901").expect("uuid");
        json!({
            "chat_format_version": CHAT_BACKUP_FORMAT_VERSION,
            "user": { "id": archive_user_id.to_string() },
            "media_assets": [{
                "id": asset_id.to_string(),
                "user_id": archive_user_id.to_string(),
                "filename": "photo.png",
                "storage_key": storage_key,
                "mime_type": "image/png",
                "file_size": 32,
                "checksum": "abc123"
            }]
        })
        .as_object()
        .expect("archive object")
        .clone()
    }

    #[test]
    fn restore_plan_storage_key_allows_owned_upload_path() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000911").expect("uuid");
        let storage_key = format!("uploads/{user_id}/2026/04/abcd1234_photo.png");
        let data = base_archive_with_media(user_id, json!(storage_key));

        plan_restore_import_from_data_json(&data)
            .expect("valid owned upload storage_key should pass restore planning");
        validate_restore_media_assets_for_user(&data, user_id)
            .expect("valid owned upload storage_key should pass target-user check");
    }

    #[test]
    fn restore_plan_storage_key_rejects_traversal_absolute_non_upload_and_cross_user() {
        let user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000911").expect("uuid");
        let other_user = Uuid::parse_str("00000000-0000-0000-0000-000000000912").expect("uuid");

        let invalid_keys = [
            format!("uploads/{other_user}/secret.png"),
            format!("uploads/{other_user}/2026/04/abcd1234_secret.png"),
            "backups/1/dump.tar.gz".to_string(),
            format!("backups/{user_id}/2026-04-01.tar.gz"),
            format!("exports/{user_id}/job.tar.gz"),
            "../etc/passwd".to_string(),
            "/etc/passwd".to_string(),
            format!("uploads/{user_id}/2026/04/..\\secret.png"),
            format!("uploads/{user_id}/2026/04/bad\0name.png"),
            format!("uploads/{user_id}/2026/04/."),
            format!("uploads/{user_id}/2026/04/.."),
            format!("uploads/{user_id}/2026/13/abcd1234_photo.png"),
        ];

        for key in invalid_keys {
            let data = base_archive_with_media(user_id, json!(key));
            let err = plan_restore_import_from_data_json(&data)
                .expect_err(&format!("restore plan must reject storage_key: {key:?}"));
            assert!(matches!(
                err,
                RestoreArchiveInspectionError::InvalidImportGraph(_)
            ));
            assert!(
                validate_restore_media_storage_key(user_id, &key).is_err(),
                "target-user validator must reject storage_key: {key:?}"
            );
        }

        let missing_key = base_archive_with_media(user_id, serde_json::Value::Null);
        assert!(plan_restore_import_from_data_json(&missing_key).is_err());

        let valid_for_other = format!("uploads/{other_user}/2026/04/abcd1234_photo.png");
        let other_archive = base_archive_with_media(other_user, json!(valid_for_other));
        assert!(
            validate_restore_media_assets_for_user(&other_archive, user_id).is_err(),
            "importing another user's archive media_assets must be rejected for target user"
        );
        assert!(
            validate_restore_media_storage_key(
                Uuid::nil(),
                &format!("uploads/{}/2026/04/abcd1234_photo.png", Uuid::nil())
            )
            .is_err(),
            "nil target user_id must be rejected"
        );
    }

    #[test]
    fn restore_plan_storage_key_rejects_mixed_owner_media_assets_without_user_metadata() {
        let user_a = Uuid::parse_str("00000000-0000-0000-0000-000000000913").expect("uuid");
        let user_b = Uuid::parse_str("00000000-0000-0000-0000-000000000914").expect("uuid");
        let asset_1 = Uuid::parse_str("00000000-0000-0000-0000-000000000915").expect("uuid");
        let asset_2 = Uuid::parse_str("00000000-0000-0000-0000-000000000916").expect("uuid");

        let single_owner = json!({
            "chat_format_version": CHAT_BACKUP_FORMAT_VERSION,
            "media_assets": [
                {
                    "id": asset_1.to_string(),
                    "user_id": user_a.to_string(),
                    "filename": "one.png",
                    "storage_key": format!("uploads/{user_a}/2026/04/aaaa1111_one.png"),
                    "mime_type": "image/png",
                    "file_size": 16,
                    "checksum": "abc123"
                },
                {
                    "id": asset_2.to_string(),
                    "user_id": user_a.to_string(),
                    "filename": "two.png",
                    "storage_key": format!("uploads/{user_a}/2026/04/bbbb2222_two.png"),
                    "mime_type": "image/png",
                    "file_size": 16,
                    "checksum": "def456"
                }
            ]
        })
        .as_object()
        .expect("archive object")
        .clone();
        plan_restore_import_from_data_json(&single_owner)
            .expect("consistent single-owner media_assets without user block should pass");

        let mixed_owner = json!({
            "chat_format_version": CHAT_BACKUP_FORMAT_VERSION,
            "media_assets": [
                {
                    "id": asset_1.to_string(),
                    "user_id": user_a.to_string(),
                    "filename": "one.png",
                    "storage_key": format!("uploads/{user_a}/2026/04/aaaa1111_one.png"),
                    "mime_type": "image/png",
                    "file_size": 16,
                    "checksum": "abc123"
                },
                {
                    "id": asset_2.to_string(),
                    "user_id": user_b.to_string(),
                    "filename": "two.png",
                    "storage_key": format!("uploads/{user_b}/2026/04/bbbb2222_two.png"),
                    "mime_type": "image/png",
                    "file_size": 16,
                    "checksum": "def456"
                }
            ]
        })
        .as_object()
        .expect("archive object")
        .clone();
        let err = plan_restore_import_from_data_json(&mixed_owner)
            .expect_err("mixed-owner media_assets without user block must be rejected");
        assert!(matches!(
            err,
            RestoreArchiveInspectionError::InvalidImportGraph(_)
        ));
    }

    #[test]
    fn read_bounded_and_copy_bounded_reject_high_ratio_gzip_bomb_and_check_exact_boundary() {
        // 4 MiB of zeros compresses into a few KiB (high-ratio gzip bomb).
        let mut encoder = GzEncoder::new(Vec::new(), Compression::best());
        let zero_chunk = vec![0u8; 64 * 1024];
        for _ in 0..64 {
            encoder
                .write_all(&zero_chunk)
                .expect("write zeros to gzip bomb");
        }
        let bomb_gz = encoder.finish().expect("finish gzip bomb");
        assert!(
            bomb_gz.len() < 16 * 1024,
            "expected high-ratio gzip bomb, compressed len was {}",
            bomb_gz.len()
        );

        let err = read_bounded(GzDecoder::new(&bomb_gz[..]), 64 * 1024, "data.json")
            .expect_err("read_bounded must reject 4 MiB gzip bomb at 64 KiB cap");
        assert!(matches!(
            err,
            RestoreArchiveInspectionError::ArchiveLimitExceeded(_)
        ));

        let mut sink = io::sink();
        let err = copy_bounded(
            GzDecoder::new(&bomb_gz[..]),
            &mut sink,
            64 * 1024,
            "uploads/bomb.bin",
        )
        .expect_err("copy_bounded must reject 4 MiB gzip bomb at 64 KiB cap");
        assert!(matches!(
            err,
            RestoreArchiveInspectionError::ArchiveLimitExceeded(_)
        ));

        // Exact boundary: max_bytes succeeds, max_bytes + 1 fails.
        let exact = vec![b'x'; 256];
        let read_exact =
            read_bounded(Cursor::new(&exact), 256, "exact").expect("exact limit must succeed");
        assert_eq!(read_exact.len(), 256);

        let mut copied_exact = Vec::new();
        let copied_len = copy_bounded(Cursor::new(&exact), &mut copied_exact, 256, "exact")
            .expect("exact copy limit must succeed");
        assert_eq!(copied_len, 256);
        assert_eq!(copied_exact, exact);

        let over_by_one = vec![b'x'; 257];
        assert!(matches!(
            read_bounded(Cursor::new(&over_by_one), 256, "over"),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            copy_bounded(Cursor::new(&over_by_one), &mut Vec::new(), 256, "over"),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
    }

    #[test]
    fn restore_archive_rejects_high_ratio_data_json_bomb_across_all_entrypoints() {
        let temp = TempTestDir::new("restore-data-bomb");
        let archive_path = temp.path().join("bomb.tar.gz");
        let two_mib_zeros = vec![b' '; 2 * 1024 * 1024];
        write_tar_gz_entries(&archive_path, &[("data.json", &two_mib_zeros)]);

        let compressed_size = fs::metadata(&archive_path).expect("archive metadata").len();
        assert!(
            compressed_size < 32 * 1024,
            "archive should stay tiny on disk while decompressing to 2 MiB (got {compressed_size} bytes)"
        );

        let limits = RestoreArchiveLimits {
            max_entries: 64,
            max_data_json_bytes: 16 * 1024,
            max_bank_archive_bytes: 16 * 1024,
            max_upload_file_bytes: 16 * 1024,
            max_total_bytes: 64 * 1024,
        };

        assert!(matches!(
            inspect_restore_archive_with_limits(&archive_path, limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            read_restore_archive_payload_with_limits(&archive_path, limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            stage_restore_upload_files_with_limits(
                &archive_path,
                &temp.path().join("uploads"),
                &temp.path().join("stage"),
                &temp.path().join("backup"),
                limits,
            ),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
    }

    #[test]
    fn restore_archive_rejects_oversized_hindsight_bank_upload_and_total_decompressed_bytes() {
        let temp = TempTestDir::new("restore-size-caps");
        let char_id = Uuid::parse_str("00000000-0000-0000-0000-000000000971").expect("uuid");
        let data_json = serde_json::to_vec(&json!({
            "chat_format_version": CHAT_BACKUP_FORMAT_VERSION
        }))
        .expect("data.json bytes");
        let manifest_json = serde_json::to_vec(&json!({
            "format_version": 1,
            "banks": [{
                "character_id": char_id,
                "archive": format!("hindsight/banks/{char_id}.zip")
            }]
        }))
        .expect("manifest bytes");
        let small_limits = RestoreArchiveLimits {
            max_entries: 64,
            max_data_json_bytes: 16 * 1024,
            max_bank_archive_bytes: 16 * 1024,
            max_upload_file_bytes: 16 * 1024,
            max_total_bytes: 32 * 1024,
        };

        // 1. Oversized Hindsight bank zip bomb (2 MiB of zeros).
        let bank_bomb_path = temp.path().join("bank-bomb.tar.gz");
        let two_mib_zeros = vec![0u8; 2 * 1024 * 1024];
        let bank_entry_name = format!("hindsight/banks/{char_id}.zip");
        write_tar_gz_entries(
            &bank_bomb_path,
            &[
                ("data.json", &data_json),
                ("hindsight/manifest.json", &manifest_json),
                (&bank_entry_name, &two_mib_zeros),
            ],
        );
        assert!(matches!(
            inspect_restore_archive_with_limits(&bank_bomb_path, small_limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            read_restore_archive_payload_with_limits(&bank_bomb_path, small_limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));

        // 2. Oversized upload file bomb (2 MiB of zeros) leaves existing uploads untouched.
        let upload_bomb_path = temp.path().join("upload-bomb.tar.gz");
        write_tar_gz_entries(
            &upload_bomb_path,
            &[
                ("data.json", &data_json),
                ("uploads/2026/04/bomb.bin", &two_mib_zeros),
            ],
        );
        let uploads_dir = temp.path().join("uploads");
        let stage_dir = temp.path().join("stage");
        let backup_dir = temp.path().join("backup");
        fs::create_dir_all(&uploads_dir).expect("create uploads dir");
        fs::write(uploads_dir.join("existing.txt"), b"keep-me").expect("seed existing upload");

        assert!(matches!(
            inspect_restore_archive_with_limits(&upload_bomb_path, small_limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            read_restore_archive_payload_with_limits(&upload_bomb_path, small_limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            stage_restore_upload_files_with_limits(
                &upload_bomb_path,
                &uploads_dir,
                &stage_dir,
                &backup_dir,
                small_limits,
            ),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert_eq!(
            fs::read(uploads_dir.join("existing.txt")).expect("existing upload preserved"),
            b"keep-me"
        );
        assert!(!stage_dir.exists());

        // 3. Cumulative decompressed bytes across multiple individually valid entries exceed total cap.
        let total_bomb_path = temp.path().join("total-bomb.tar.gz");
        let chunk_12k = vec![b'a'; 12 * 1024];
        write_tar_gz_entries(
            &total_bomb_path,
            &[
                ("data.json", &data_json),
                ("uploads/2026/04/part1.bin", &chunk_12k),
                ("uploads/2026/04/part2.bin", &chunk_12k),
                ("uploads/2026/04/part3.bin", &chunk_12k),
            ],
        );
        assert!(matches!(
            inspect_restore_archive_with_limits(&total_bomb_path, small_limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            read_restore_archive_payload_with_limits(&total_bomb_path, small_limits),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
        assert!(matches!(
            stage_restore_upload_files_with_limits(
                &total_bomb_path,
                &uploads_dir,
                &stage_dir,
                &backup_dir,
                small_limits,
            ),
            Err(RestoreArchiveInspectionError::ArchiveLimitExceeded(_))
        ));
    }

    #[test]
    fn restore_archive_rejects_entry_count_bomb_against_public_default_limit() {
        let temp = TempTestDir::new("restore-entry-bomb");
        let archive_path = temp.path().join("many-entries.tar.gz");
        {
            let file = File::create(&archive_path).expect("create entry-bomb archive");
            let encoder = GzEncoder::new(file, Compression::fast());
            let mut tar = TarBuilder::new(encoder);

            let data_json = br#"{"chat_format_version":1}"#;
            let mut data_header = TarHeader::new_gnu();
            data_header.set_size(data_json.len() as u64);
            data_header.set_mode(0o644);
            data_header.set_cksum();
            tar.append_data(&mut data_header, "data.json", Cursor::new(data_json))
                .expect("append data.json");

            // Total entries = 1 (data.json) + MAX_ARCHIVE_ENTRIES = MAX_ARCHIVE_ENTRIES + 1.
            for idx in 0..MAX_ARCHIVE_ENTRIES {
                let mut header = TarHeader::new_gnu();
                header.set_size(0);
                header.set_mode(0o644);
                header.set_cksum();
                let name = format!("uploads/2026/04/f{idx}.txt");
                tar.append_data(&mut header, &name, io::empty())
                    .expect("append empty upload entry");
            }
            tar.finish().expect("finish tar");
            let encoder = tar.into_inner().expect("unwrap gz encoder");
            encoder.finish().expect("finish gz stream");
        }

        for err in [
            inspect_restore_archive(&archive_path)
                .expect_err("inspect must reject >MAX_ARCHIVE_ENTRIES"),
            read_restore_archive_payload(&archive_path)
                .expect_err("payload read must reject >MAX_ARCHIVE_ENTRIES"),
            stage_restore_upload_files(
                &archive_path,
                temp.path().join("uploads"),
                temp.path().join("stage"),
                temp.path().join("backup"),
            )
            .expect_err("upload staging must reject >MAX_ARCHIVE_ENTRIES"),
        ] {
            assert!(
                matches!(
                    err,
                    RestoreArchiveInspectionError::ArchiveLimitExceeded(ref msg)
                        if msg.contains("entry count")
                ),
                "expected entry-count ArchiveLimitExceeded, got {err:?}"
            );
        }
    }

    #[test]
    fn restore_archive_reads_and_stages_valid_archive_within_limits() {
        let temp = TempTestDir::new("restore-valid-archive");
        let archive_path = temp.path().join("valid.tar.gz");
        let char_id = Uuid::parse_str("00000000-0000-0000-0000-000000000972").expect("uuid");
        let data_json = serde_json::to_vec(&json!({
            "chat_format_version": CHAT_BACKUP_FORMAT_VERSION,
            "ai_characters": [{ "id": char_id, "name": "Mina" }]
        }))
        .expect("data.json bytes");
        let manifest_json = serde_json::to_vec(&json!({
            "format_version": 1,
            "banks": [{
                "character_id": char_id,
                "archive": format!("hindsight/banks/{char_id}.zip")
            }]
        }))
        .expect("manifest bytes");
        let bank_zip = b"PK\x03\x04valid-hindsight-bank";
        let upload_bytes = b"png-image-payload";
        let bank_entry_name = format!("hindsight/banks/{char_id}.zip");

        write_tar_gz_entries(
            &archive_path,
            &[
                ("data.json", &data_json),
                ("hindsight/manifest.json", &manifest_json),
                (&bank_entry_name, bank_zip),
                ("uploads/2026/04/photo.png", upload_bytes),
            ],
        );

        let inspection = inspect_restore_archive(&archive_path).expect("inspect valid archive");
        assert_eq!(
            inspection.upload_file_entries,
            vec!["uploads/2026/04/photo.png".to_string()]
        );

        let payload = read_restore_archive_payload(&archive_path).expect("read valid payload");
        assert_eq!(payload.hindsight_bank_archives.len(), 1);
        assert_eq!(payload.hindsight_bank_archives[0].character_id, char_id);
        assert_eq!(payload.hindsight_bank_archives[0].archive, bank_zip);

        let uploads_dir = temp.path().join("uploads");
        let stage_dir = temp.path().join("stage");
        let backup_dir = temp.path().join("backup");
        fs::create_dir_all(&uploads_dir).expect("create existing uploads dir");
        fs::write(uploads_dir.join("stale.txt"), b"old").expect("seed old file");

        let staged =
            stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
                .expect("stage valid uploads");
        assert!(staged.replaced_existing_uploads);
        assert_eq!(
            staged.staged_files,
            vec!["uploads/2026/04/photo.png".to_string()]
        );
        assert_eq!(
            fs::read(uploads_dir.join("2026/04/photo.png")).expect("staged upload content"),
            upload_bytes
        );
        assert!(!uploads_dir.join("stale.txt").exists());
    }
}
