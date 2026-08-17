use std::{
    collections::{BTreeMap, BTreeSet, HashMap, HashSet},
    fs::{self, File},
    io::Read,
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

use crate::cleanup_handoff_evidence::{
    CleanupPartialArtifactWriteObservationContract, CleanupPartialArtifactWriteObservationRequest,
    materialize_cleanup_partial_artifact_write_observation,
};

pub const CHAT_BACKUP_FORMAT_VERSION: i64 = 1;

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
    "chat_messages",
    "chat_message_assets",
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
    "memory_generic",
    "memory_visibility_config",
    "memory_audit_log",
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
    ("auto_fill_configs", "character_id", "ai_characters"),
    (
        "calendar_festival_preferences",
        "character_id",
        "ai_characters",
    ),
    ("ai_diary_entries", "character_id", "ai_characters"),
    ("memory_world_anchor", "character_id", "ai_characters"),
    ("memory_mental_state", "character_id", "ai_characters"),
    ("memory_characters", "character_id", "ai_characters"),
    ("memory_tasks", "character_id", "ai_characters"),
    ("memory_chat_summaries", "character_id", "ai_characters"),
    ("memory_events", "character_id", "ai_characters"),
    ("memory_generic", "character_id", "ai_characters"),
    ("memory_visibility_config", "character_id", "ai_characters"),
    ("memory_audit_log", "character_id", "ai_characters"),
    ("chat_messages", "conversation_id", "conversations"),
    ("chat_message_assets", "message_id", "chat_messages"),
    ("chat_message_assets", "media_asset_id", "media_assets"),
    ("stickers", "pack_id", "sticker_packs"),
    ("stickers", "media_asset_id", "media_assets"),
    ("prompt_blocks", "template_id", "prompt_templates"),
    (
        "table_fill_scheme_blocks",
        "scheme_id",
        "table_fill_schemes",
    ),
    ("ai_moment_media", "moment_id", "ai_moments"),
    ("ai_moment_media", "media_asset_id", "media_assets"),
    ("ai_moment_interactions", "moment_id", "ai_moments"),
];

const RESTORE_OPTIONAL_INTERNAL_FOREIGN_KEYS: &[(&str, &str, &str)] = &[
    ("conversations", "active_message_id", "chat_messages"),
    ("chat_messages", "parent_id", "chat_messages"),
    ("memory_chat_summaries", "conversation_id", "conversations"),
    ("auto_fill_configs", "scheme_id", "table_fill_schemes"),
    ("auto_fill_configs", "table_scheme_id", "table_schemes"),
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
pub const RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE: &str = concat!(
    "Rust restore upload rollback-discoverability planning is a non-mutating leaf proof only: ",
    "it lists archive upload entries and currently Python-visible upload files before a restore swap, ",
    "and does not execute restore/import, prove no-dual-consumer closeout, transfer storage/artifact ",
    "ownership, broaden /api, or retire Python.",
);

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArchiveInspection {
    pub data_json_tables: Vec<String>,
    pub upload_file_entries: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArchivePayload {
    pub data_json: Value,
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

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreUploadRollbackDiscoverabilityPlan {
    pub archive_upload_file_entries: Vec<String>,
    pub existing_upload_file_entries: Vec<String>,
    pub upload_stage_would_replace_existing: bool,
    pub stop_line: String,
}

pub const RESTORE_UPLOAD_ROLLBACK_IMPACT_STOP_LINE: &str = concat!(
    "Rust restore upload rollback impact planning is a non-mutating pre-stage classification proof only: ",
    "it classifies archive uploads that would replace currently visible upload files, archive uploads ",
    "that would be new, and currently visible upload files outside the archive before staging, ",
    "and does not execute restore/import, prove rollback-after-effects, transfer restore runtime ",
    "ownership, prove storage/artifact handoff, broad /api cutover, or Python retirement.",
);

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreUploadRollbackImpactPlan {
    pub archive_upload_file_entries: Vec<String>,
    pub existing_upload_file_entries: Vec<String>,
    pub archive_uploads_replacing_existing_entries: Vec<String>,
    pub archive_uploads_new_entries: Vec<String>,
    pub existing_uploads_not_in_archive_entries: Vec<String>,
    pub upload_stage_would_replace_existing: bool,
    pub impact_classification_ready: bool,
    pub rollback_discoverability_stop_line: String,
    pub stop_line: String,
}

pub const RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE: &str = concat!(
    "Rust restore upload post-stage visibility planning is a local stage-result consistency proof only: ",
    "it compares staged upload entries with currently visible uploads-root files after staging, ",
    "and does not prove restore/import execution owner transfer, restore runtime handoff, ",
    "storage/artifact handoff, broad /api cutover, or Python retirement.",
);

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreUploadPostStageVisibilityPlan {
    pub staged_upload_file_entries: Vec<String>,
    pub visible_upload_file_entries: Vec<String>,
    pub missing_visible_staged_upload_entries: Vec<String>,
    pub unexpected_visible_upload_entries: Vec<String>,
    pub stage_result_visibility_ready: bool,
    pub replaced_existing_uploads: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArtifactCleanupEvidenceRequest {
    pub archive_filename: String,
    pub archive_size_bytes: i64,
    pub preflight: RestoreArchivePreflight,
    pub rollback_discoverability: RestoreUploadRollbackDiscoverabilityPlan,
    #[serde(default)]
    pub post_stage_visibility: Option<RestoreUploadPostStageVisibilityPlan>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreArtifactCleanupEvidenceContract {
    pub partial_observation: CleanupPartialArtifactWriteObservationContract,
    pub archive_filename: String,
    pub archive_size_bytes: i64,
    pub import_table_count: usize,
    pub upload_file_count: usize,
    pub rollback_existing_upload_count: usize,
    pub staged_upload_file_count: usize,
    pub visible_upload_file_count: usize,
    pub post_stage_visibility_ready: bool,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub rollback_discoverability_stop_line: String,
    pub post_stage_visibility_stop_line: Option<String>,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE: &str = "Restore artifact cleanup evidence is Rust evidence-matrix prep only: it records one Rust-visible restore archive with import preflight, upload rollback-discoverability planning, and post-stage upload visibility evidence when the archive stages uploads as restore_artifact write/discover evidence while intentionally leaving restore/import execution owner transfer, old-owner stop-writing, old-cleaner disablement, real post-handoff rollback discoverability, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven.";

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

pub(crate) fn restore_upload_effect_path_shape_ready(path: &str) -> bool {
    validate_upload_archive_path(path).is_ok()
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

fn is_archive_basename_tar_gz(filename: &str) -> bool {
    filename.ends_with(".tar.gz")
        && !filename.contains('/')
        && !filename.contains('\\')
        && filename != ".tar.gz"
}

pub(crate) fn restore_archive_filename_shape_ready(filename: &str) -> bool {
    is_archive_basename_tar_gz(filename)
}

pub(crate) fn restore_artifact_summary_ref_shape_ready(reference: &str) -> bool {
    let Some(relative_ref) = reference.strip_prefix(".omx/artifacts/") else {
        return false;
    };
    !relative_ref.is_empty()
        && !reference.contains('\\')
        && reference.ends_with("/summary.json")
        && relative_ref.split('/').all(|segment| {
            !segment.is_empty()
                && segment != "."
                && segment != ".."
                && segment.chars().all(|character| {
                    character.is_ascii_alphanumeric() || matches!(character, '-' | '_' | '.')
                })
        })
}

fn open_restore_archive(
    archive_path: &Path,
) -> Result<Archive<GzDecoder<File>>, RestoreArchiveInspectionError> {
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
        let Some(config) = row.get("config") else {
            continue;
        };
        if config.is_null() {
            continue;
        }
        let config = config.as_object().ok_or_else(|| {
            RestoreArchiveInspectionError::InvalidImportGraph(
                "user_model_profiles.config must be a JSON object or null".to_string(),
            )
        })?;
        if config.get("model_preset_id").is_none_or(Value::is_null) {
            continue;
        }
        preset_ids.insert(required_import_graph_uuid(
            config,
            "user_model_profiles.config",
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
        if !row
            .get("user_profile_id")
            .is_some_and(json_value_is_python_truthy)
        {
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

fn json_value_is_python_truthy(value: &Value) -> bool {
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
                .filter(|row| {
                    !row.get("user_profile_id")
                        .is_some_and(json_value_is_python_truthy)
                })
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
    let mut archive = open_restore_archive(archive_path.as_ref())?;
    let mut data_json: Option<Value> = None;
    let mut upload_file_entries = Vec::new();
    let mut seen_upload_file_entries = BTreeSet::new();

    let entries = archive
        .entries()
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    for entry in entries {
        let mut entry = entry.map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        let entry_path: PathBuf = entry
            .path()
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?
            .into_owned();
        let raw_path = entry_path.to_string_lossy();
        let normalized_path = normalize_archive_path(&entry_path);
        reject_raw_backslash_upload_archive_path(&raw_path, &normalized_path)?;

        if normalized_path == "data.json" {
            if entry.header().entry_type().is_file() {
                let mut body = String::new();
                entry
                    .read_to_string(&mut body)
                    .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
                data_json = Some(
                    serde_json::from_str(&body)
                        .map_err(|err| RestoreArchiveInspectionError::Json(err.to_string()))?,
                );
            }
            continue;
        }

        if normalized_path.starts_with("uploads/") && entry.header().entry_type().is_file() {
            push_unique_upload_file_entry(
                &mut upload_file_entries,
                &mut seen_upload_file_entries,
                normalized_path,
            )?;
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

pub fn read_restore_archive_payload(
    archive_path: impl AsRef<Path>,
) -> Result<RestoreArchivePayload, RestoreArchiveInspectionError> {
    let mut archive = open_restore_archive(archive_path.as_ref())?;
    let mut data_json: Option<Value> = None;
    let mut upload_file_entries = Vec::new();
    let mut seen_upload_file_entries = BTreeSet::new();

    let entries = archive
        .entries()
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
    for entry in entries {
        let mut entry = entry.map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        let entry_path: PathBuf = entry
            .path()
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?
            .into_owned();
        let raw_path = entry_path.to_string_lossy();
        let normalized_path = normalize_archive_path(&entry_path);
        reject_raw_backslash_upload_archive_path(&raw_path, &normalized_path)?;

        if normalized_path == "data.json" {
            if entry.header().entry_type().is_file() {
                let mut body = String::new();
                entry
                    .read_to_string(&mut body)
                    .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
                data_json = Some(
                    serde_json::from_str(&body)
                        .map_err(|err| RestoreArchiveInspectionError::Json(err.to_string()))?,
                );
            }
            continue;
        }

        if normalized_path.starts_with("uploads/") && entry.header().entry_type().is_file() {
            push_unique_upload_file_entry(
                &mut upload_file_entries,
                &mut seen_upload_file_entries,
                normalized_path,
            )?;
        }
    }

    let data_json = data_json.ok_or(RestoreArchiveInspectionError::MissingDataJson)?;
    parse_data_json_object(data_json.clone())?;
    upload_file_entries.sort();

    Ok(RestoreArchivePayload {
        data_json,
        upload_file_entries,
    })
}

pub(crate) fn plan_restore_import_from_data_json(
    data_json: &serde_json::Map<String, Value>,
) -> Result<RestoreImportPlan, RestoreArchiveInspectionError> {
    validate_restore_message_graph(data_json)?;
    validate_restore_internal_foreign_keys(data_json)?;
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

fn collect_existing_upload_file_entries(
    uploads_dir: &Path,
) -> Result<Vec<String>, RestoreArchiveInspectionError> {
    let Ok(root_file_type) = fs::symlink_metadata(uploads_dir).map(|metadata| metadata.file_type())
    else {
        return Ok(vec![]);
    };
    if !root_file_type.is_dir() {
        return Ok(vec![]);
    }

    let mut entries = Vec::new();
    collect_existing_upload_file_entries_inner(uploads_dir, uploads_dir, &mut entries)?;
    entries.sort();
    Ok(entries)
}

fn collect_existing_upload_file_entries_inner(
    uploads_root: &Path,
    current_dir: &Path,
    entries: &mut Vec<String>,
) -> Result<(), RestoreArchiveInspectionError> {
    for entry in fs::read_dir(current_dir)
        .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?
    {
        let entry = entry.map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        let file_type = entry
            .file_type()
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        if file_type.is_symlink() {
            continue;
        }
        let path = entry.path();
        if file_type.is_dir() {
            collect_existing_upload_file_entries_inner(uploads_root, &path, entries)?;
            continue;
        }
        if !file_type.is_file() {
            continue;
        }
        let relative_path = path
            .strip_prefix(uploads_root)
            .map_err(|err| RestoreArchiveInspectionError::Io(err.to_string()))?;
        let normalized_path = format!("uploads/{}", normalize_archive_path(relative_path));
        validate_upload_archive_path(&normalized_path)?;
        entries.push(normalized_path);
    }
    Ok(())
}

pub fn plan_restore_upload_rollback_discoverability(
    archive_path: impl AsRef<Path>,
    uploads_dir: impl AsRef<Path>,
) -> Result<RestoreUploadRollbackDiscoverabilityPlan, RestoreArchiveInspectionError> {
    let uploads_dir = uploads_dir.as_ref();
    let inspection = inspect_restore_archive(archive_path)?;
    let existing_upload_file_entries = collect_existing_upload_file_entries(uploads_dir)?;
    let uploads_root_exists = restore_uploads_root_exists_no_follow(uploads_dir)?;

    Ok(RestoreUploadRollbackDiscoverabilityPlan {
        upload_stage_would_replace_existing: !inspection.upload_file_entries.is_empty()
            && uploads_root_exists,
        archive_upload_file_entries: inspection.upload_file_entries,
        existing_upload_file_entries,
        stop_line: RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE.to_string(),
    })
}

fn validate_restore_artifact_upload_entries(
    upload_entries: &[String],
    unsafe_message: &'static str,
    duplicate_message: &'static str,
) -> Result<(), &'static str> {
    let mut seen_entries = BTreeSet::new();
    for entry in upload_entries {
        validate_upload_archive_path(entry).map_err(|_| unsafe_message)?;
        if !seen_entries.insert(entry.as_str()) {
            return Err(duplicate_message);
        }
    }
    Ok(())
}

fn validated_upload_entry_set(
    upload_entries: &[String],
) -> Result<BTreeSet<String>, RestoreArchiveInspectionError> {
    let mut entries = BTreeSet::new();
    for entry in upload_entries {
        validate_upload_archive_path(entry)?;
        if !entries.insert(entry.clone()) {
            return Err(RestoreArchiveInspectionError::DuplicateUploadPath(
                entry.clone(),
            ));
        }
    }
    Ok(entries)
}

pub fn plan_restore_upload_rollback_impact(
    discoverability: &RestoreUploadRollbackDiscoverabilityPlan,
) -> Result<RestoreUploadRollbackImpactPlan, RestoreArchiveInspectionError> {
    if discoverability.stop_line != RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE {
        return Err(RestoreArchiveInspectionError::Io(
            "restore rollback discoverability stop_line mismatch".to_string(),
        ));
    }

    let archive_upload_entries =
        validated_upload_entry_set(&discoverability.archive_upload_file_entries)?;
    let existing_upload_entries =
        validated_upload_entry_set(&discoverability.existing_upload_file_entries)?;
    let archive_uploads_replacing_existing_entries = archive_upload_entries
        .intersection(&existing_upload_entries)
        .cloned()
        .collect::<Vec<_>>();
    let archive_uploads_new_entries = archive_upload_entries
        .difference(&existing_upload_entries)
        .cloned()
        .collect::<Vec<_>>();
    let existing_uploads_not_in_archive_entries = existing_upload_entries
        .difference(&archive_upload_entries)
        .cloned()
        .collect::<Vec<_>>();
    let impact_classification_ready = archive_uploads_replacing_existing_entries.len()
        + archive_uploads_new_entries.len()
        == archive_upload_entries.len()
        && archive_uploads_replacing_existing_entries.len()
            + existing_uploads_not_in_archive_entries.len()
            == existing_upload_entries.len();

    Ok(RestoreUploadRollbackImpactPlan {
        archive_upload_file_entries: archive_upload_entries.into_iter().collect(),
        existing_upload_file_entries: existing_upload_entries.into_iter().collect(),
        archive_uploads_replacing_existing_entries,
        archive_uploads_new_entries,
        existing_uploads_not_in_archive_entries,
        upload_stage_would_replace_existing: discoverability.upload_stage_would_replace_existing,
        impact_classification_ready,
        rollback_discoverability_stop_line: discoverability.stop_line.clone(),
        stop_line: RESTORE_UPLOAD_ROLLBACK_IMPACT_STOP_LINE.to_string(),
    })
}

pub fn plan_restore_upload_post_stage_visibility(
    stage_result: &RestoreUploadStageResult,
    uploads_dir: impl AsRef<Path>,
) -> Result<RestoreUploadPostStageVisibilityPlan, RestoreArchiveInspectionError> {
    let staged_upload_entries = validated_upload_entry_set(&stage_result.staged_files)?;
    let visible_upload_file_entries = collect_existing_upload_file_entries(uploads_dir.as_ref())?;
    let visible_upload_entries = validated_upload_entry_set(&visible_upload_file_entries)?;
    let missing_visible_staged_upload_entries = staged_upload_entries
        .difference(&visible_upload_entries)
        .cloned()
        .collect::<Vec<_>>();
    let unexpected_visible_upload_entries = visible_upload_entries
        .difference(&staged_upload_entries)
        .cloned()
        .collect::<Vec<_>>();

    Ok(RestoreUploadPostStageVisibilityPlan {
        staged_upload_file_entries: staged_upload_entries.into_iter().collect(),
        visible_upload_file_entries,
        stage_result_visibility_ready: missing_visible_staged_upload_entries.is_empty()
            && unexpected_visible_upload_entries.is_empty(),
        missing_visible_staged_upload_entries,
        unexpected_visible_upload_entries,
        replaced_existing_uploads: stage_result.replaced_existing_uploads,
        stop_line: RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE.to_string(),
    })
}

fn validate_restore_artifact_post_stage_visibility(
    preflight: &RestoreArchivePreflight,
    post_stage_visibility: Option<&RestoreUploadPostStageVisibilityPlan>,
) -> Result<(usize, usize, bool, Option<String>), &'static str> {
    let Some(post_stage_visibility) = post_stage_visibility else {
        if preflight.upload_file_entries.is_empty() {
            return Ok((0, 0, true, None));
        }
        return Err(
            "restore artifact post-stage visibility evidence is required for upload entries",
        );
    };

    if post_stage_visibility.stop_line != RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE {
        return Err("restore artifact post-stage visibility stop_line mismatch");
    }
    validate_restore_artifact_upload_entries(
        &post_stage_visibility.staged_upload_file_entries,
        "restore artifact post-stage staged_upload_file_entries must be safe uploads paths",
        "restore artifact post-stage staged_upload_file_entries must not contain duplicates",
    )?;
    validate_restore_artifact_upload_entries(
        &post_stage_visibility.visible_upload_file_entries,
        "restore artifact post-stage visible_upload_file_entries must be safe uploads paths",
        "restore artifact post-stage visible_upload_file_entries must not contain duplicates",
    )?;
    validate_restore_artifact_upload_entries(
        &post_stage_visibility.missing_visible_staged_upload_entries,
        "restore artifact post-stage missing_visible_staged_upload_entries must be safe uploads paths",
        "restore artifact post-stage missing_visible_staged_upload_entries must not contain duplicates",
    )?;
    validate_restore_artifact_upload_entries(
        &post_stage_visibility.unexpected_visible_upload_entries,
        "restore artifact post-stage unexpected_visible_upload_entries must be safe uploads paths",
        "restore artifact post-stage unexpected_visible_upload_entries must not contain duplicates",
    )?;

    if post_stage_visibility.staged_upload_file_entries != preflight.upload_file_entries {
        return Err("restore artifact post-stage staged uploads must match preflight uploads");
    }
    if post_stage_visibility.replaced_existing_uploads
        != preflight.upload_stage_would_replace_existing
    {
        return Err("restore artifact post-stage replacement readiness must match preflight");
    }
    if !post_stage_visibility.stage_result_visibility_ready {
        return Err("restore artifact post-stage visibility must be ready");
    }
    if !post_stage_visibility
        .missing_visible_staged_upload_entries
        .is_empty()
    {
        return Err("restore artifact post-stage visibility must not miss staged uploads");
    }
    if !post_stage_visibility
        .unexpected_visible_upload_entries
        .is_empty()
    {
        return Err("restore artifact post-stage visibility must not contain unexpected uploads");
    }
    if post_stage_visibility.visible_upload_file_entries
        != post_stage_visibility.staged_upload_file_entries
    {
        return Err("restore artifact post-stage visible uploads must match staged uploads");
    }

    Ok((
        post_stage_visibility.staged_upload_file_entries.len(),
        post_stage_visibility.visible_upload_file_entries.len(),
        true,
        Some(post_stage_visibility.stop_line.clone()),
    ))
}

pub fn materialize_restore_artifact_cleanup_evidence(
    request: &RestoreArtifactCleanupEvidenceRequest,
) -> Result<RestoreArtifactCleanupEvidenceContract, &'static str> {
    if !request.archive_filename.ends_with(".tar.gz") {
        return Err("restore artifact archive_filename must end with .tar.gz");
    }
    if !is_archive_basename_tar_gz(&request.archive_filename) {
        return Err("restore artifact archive_filename must be a basename .tar.gz");
    }
    if request.archive_size_bytes <= 0 {
        return Err("restore artifact archive_size_bytes must be positive");
    }
    if request.preflight.import_table_rows.is_empty()
        && request.preflight.upload_file_entries.is_empty()
    {
        return Err("restore artifact preflight must include import tables or upload files");
    }
    if request.rollback_discoverability.stop_line != RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE {
        return Err("restore artifact rollback discoverability stop_line mismatch");
    }
    validate_restore_artifact_upload_entries(
        &request.preflight.upload_file_entries,
        "restore artifact preflight upload_file_entries must be safe uploads paths",
        "restore artifact preflight upload_file_entries must not contain duplicates",
    )?;
    validate_restore_artifact_upload_entries(
        &request.rollback_discoverability.archive_upload_file_entries,
        "restore artifact rollback archive_upload_file_entries must be safe uploads paths",
        "restore artifact rollback archive_upload_file_entries must not contain duplicates",
    )?;
    validate_restore_artifact_upload_entries(
        &request
            .rollback_discoverability
            .existing_upload_file_entries,
        "restore artifact rollback existing_upload_file_entries must be safe uploads paths",
        "restore artifact rollback existing_upload_file_entries must not contain duplicates",
    )?;
    if request.rollback_discoverability.archive_upload_file_entries
        != request.preflight.upload_file_entries
    {
        return Err("restore artifact rollback archive uploads must match preflight uploads");
    }
    if request
        .rollback_discoverability
        .upload_stage_would_replace_existing
        != request.preflight.upload_stage_would_replace_existing
    {
        return Err("restore artifact rollback replacement readiness must match preflight");
    }

    let (
        staged_upload_file_count,
        visible_upload_file_count,
        post_stage_visibility_ready,
        post_stage_visibility_stop_line,
    ) = validate_restore_artifact_post_stage_visibility(
        &request.preflight,
        request.post_stage_visibility.as_ref(),
    )?;

    let import_table_count = request.preflight.import_table_rows.len();
    let upload_file_count = request.preflight.upload_file_entries.len();
    let rollback_existing_upload_count = request
        .rollback_discoverability
        .existing_upload_file_entries
        .len();
    let partial_observation = materialize_cleanup_partial_artifact_write_observation(
        CleanupPartialArtifactWriteObservationRequest {
            artifact_class: "restore_artifact".to_string(),
            rust_write_evidence_ref: format!(
                "restore_archive:{}:{}",
                request.archive_filename, request.archive_size_bytes
            ),
            rust_discover_or_serve_evidence_ref: format!(
                "restore_preflight:{}:tables={}:uploads={}:existing_uploads={}:post_stage_visible={}:ready={}",
                request.archive_filename,
                import_table_count,
                upload_file_count,
                rollback_existing_upload_count,
                visible_upload_file_count,
                post_stage_visibility_ready
            ),
        },
    )?;

    Ok(RestoreArtifactCleanupEvidenceContract {
        partial_observation,
        archive_filename: request.archive_filename.clone(),
        archive_size_bytes: request.archive_size_bytes,
        import_table_count,
        upload_file_count,
        rollback_existing_upload_count,
        staged_upload_file_count,
        visible_upload_file_count,
        post_stage_visibility_ready,
        rust_write_ready: true,
        rust_discover_or_serve_ready: true,
        cleanup_handoff_ready: false,
        rollback_discoverability_stop_line: request.rollback_discoverability.stop_line.clone(),
        post_stage_visibility_stop_line,
        owner_boundary:
            "Rust restore archive preflight and post-stage upload visibility evidence below Python restore/storage cleanup authority"
                .to_string(),
        stop_line: RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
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
    let archive_path = archive_path.as_ref();
    let uploads_dir = uploads_dir.as_ref();
    let stage_dir = stage_dir.as_ref();
    let backup_dir = backup_dir.as_ref();

    let inspection = inspect_restore_archive(archive_path)?;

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

    let mut archive = open_restore_archive(archive_path)?;
    let mut staged_files = Vec::new();
    let mut seen_upload_file_entries = BTreeSet::new();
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
            let raw_path = entry_path.to_string_lossy();
            let normalized_path = normalize_archive_path(&entry_path);
            reject_raw_backslash_upload_archive_path(&raw_path, &normalized_path)?;
            if !normalized_path.starts_with("uploads/") || !entry.header().entry_type().is_file() {
                continue;
            }
            validate_upload_archive_path(&normalized_path)?;
            if !seen_upload_file_entries.insert(normalized_path.clone()) {
                return Err(RestoreArchiveInspectionError::DuplicateUploadPath(
                    normalized_path,
                ));
            }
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
        collections::BTreeSet,
        fs::{self, File},
        io::Cursor,
    };

    #[cfg(unix)]
    use std::os::unix::fs::PermissionsExt;

    use flate2::{Compression, write::GzEncoder};
    use serde_json::{Value, json};
    use tar::{Builder, EntryType, Header};
    use uuid::Uuid;

    use super::{
        CHAT_BACKUP_FORMAT_VERSION, RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE,
        RESTORE_IMPORT_TABLES, RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE,
        RESTORE_UPLOAD_ROLLBACK_IMPACT_STOP_LINE, RestoreArchiveInspection,
        RestoreArchiveInspectionError, RestoreArchivePreflight,
        RestoreArtifactCleanupEvidenceRequest, RestoreImportNormalizationPlan, RestoreImportPlan,
        RestoreImportTableRows, RestoreStickerTagMigrationPlan,
        RestoreUploadPostStageVisibilityPlan, RestoreUploadRollbackDiscoverabilityPlan,
        RestoreUploadStageResult, inspect_restore_archive,
        materialize_restore_artifact_cleanup_evidence, plan_restore_archive_preflight,
        plan_restore_import_from_archive,
        plan_restore_import_from_data_json as plan_restore_import_from_data_json_impl,
        plan_restore_upload_post_stage_visibility, plan_restore_upload_rollback_discoverability,
        plan_restore_upload_rollback_impact, read_restore_archive_payload,
        rename_restore_path_no_replace, stage_restore_upload_files,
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

    fn current_chat_backup(mut value: Value) -> Value {
        let Some(data) = value.as_object_mut() else {
            return value;
        };
        data.insert(
            "chat_format_version".to_string(),
            json!(CHAT_BACKUP_FORMAT_VERSION),
        );
        if let Some(rows) = data.get_mut("chat_messages").and_then(Value::as_array_mut) {
            for row in rows {
                let Some(row) = row.as_object_mut() else {
                    continue;
                };
                if !row.contains_key("parts") {
                    let mut parts = Vec::new();
                    if let Some(thinking) = row
                        .remove("thinking")
                        .and_then(|value| value.as_str().map(str::to_string))
                        && !thinking.is_empty()
                    {
                        parts.push(json!({"type": "reasoning", "text": thinking}));
                    }
                    if let Some(content) = row
                        .remove("content")
                        .and_then(|value| value.as_str().map(str::to_string))
                        && !content.is_empty()
                    {
                        parts.push(json!({"type": "text", "text": content}));
                    }
                    row.insert("parts".to_string(), Value::Array(parts));
                }
                row.entry("metadata".to_string())
                    .or_insert_with(|| json!({}));
                row.entry("status".to_string())
                    .or_insert_with(|| json!("complete"));
                row.entry("format_version".to_string())
                    .or_insert_with(|| json!(CHAT_BACKUP_FORMAT_VERSION));
                row.remove("is_active");
                row.remove("is_deleted");
                row.remove("regen_group_id");
            }
        }
        value
    }

    fn plan_restore_import_from_data_json(
        data_json: &serde_json::Map<String, Value>,
    ) -> Result<RestoreImportPlan, RestoreArchiveInspectionError> {
        let normalized = current_chat_backup(Value::Object(data_json.clone()));
        plan_restore_import_from_data_json_impl(
            normalized
                .as_object()
                .expect("current backup helper must preserve object"),
        )
    }

    fn write_archive(path: &std::path::Path, entries: &[(&str, Vec<u8>)]) {
        let file = File::create(path).expect("archive should create");
        let encoder = GzEncoder::new(file, Compression::default());
        let mut builder = Builder::new(encoder);
        for (entry_path, bytes) in entries {
            if *entry_path == "data.json"
                && let Ok(value) = serde_json::from_slice::<Value>(bytes)
            {
                let normalized = serde_json::to_vec(&current_chat_backup(value))
                    .expect("normalized backup data must serialize");
                append_bytes(&mut builder, entry_path, &normalized);
            } else {
                append_bytes(&mut builder, entry_path, bytes);
            }
        }
        builder.finish().expect("tar should finish");
        builder
            .into_inner()
            .expect("encoder should finish")
            .finish()
            .expect("gzip should finish");
    }

    fn write_archive_with_symlink(
        path: &std::path::Path,
        symlink_path: &str,
        symlink_target: &str,
        regular_entries: &[(&str, Vec<u8>)],
    ) {
        let file = File::create(path).expect("archive should create");
        let encoder = GzEncoder::new(file, Compression::default());
        let mut builder = Builder::new(encoder);
        let mut header = Header::new_gnu();
        header.set_entry_type(EntryType::Symlink);
        header.set_size(0);
        header.set_cksum();
        builder
            .append_link(&mut header, symlink_path, symlink_target)
            .expect("symlink entry should append");
        for (entry_path, bytes) in regular_entries {
            append_bytes(&mut builder, entry_path, bytes);
        }
        builder.finish().expect("tar should finish");
        builder
            .into_inner()
            .expect("encoder should finish")
            .finish()
            .expect("gzip should finish");
    }

    fn empty_normalization_plan() -> RestoreImportNormalizationPlan {
        RestoreImportNormalizationPlan {
            restorable_user_metadata_fields: vec![],
            sticker_legacy_field_cleanup_rows: 0,
            sticker_tag_migrations: vec![],
            ai_character_profile_fields_to_clear: 0,
            conversation_rows_needing_default_profile: 0,
        }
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
                    "chat_format_version".to_string(),
                    "media_assets".to_string(),
                    "user".to_string(),
                ],
                upload_file_entries: vec!["uploads/user/image.png".to_string()],
            }
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    #[cfg(unix)]
    fn inspect_restore_archive_rejects_symlinked_archive_leaf() {
        let path = temp_archive_path("symlink-archive.tar.gz");
        let root = path.parent().expect("parent dir").to_path_buf();
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-restore-archive-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_archive = outside_dir.join("outside.tar.gz");
        write_archive(&outside_archive, &[("data.json", b"{}".to_vec())]);
        std::os::unix::fs::symlink(&outside_archive, &path)
            .expect("archive symlink should be creatable");

        let err = inspect_restore_archive(&path).expect_err("symlinked archive should fail");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::Io(
                "restore archive path must be a regular file".to_string()
            )
        );
        assert!(
            fs::symlink_metadata(&path)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "restore archive inspection must not replace or follow symlinked archive leaves"
        );
        assert!(outside_archive.exists());

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_dir);
    }

    #[test]
    #[cfg(unix)]
    fn inspect_restore_archive_rejects_symlinked_archive_parent() {
        let path = temp_archive_path("parent-symlink-archive.tar.gz");
        let root = path.parent().expect("parent dir").to_path_buf();
        let symlink_parent = root.join("backup-parent-symlink");
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-restore-archive-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_archive = outside_dir.join("incoming.tar.gz");
        write_archive(&outside_archive, &[("data.json", b"{}".to_vec())]);
        std::os::unix::fs::symlink(&outside_dir, &symlink_parent)
            .expect("archive parent symlink should be creatable");
        let archive_path = symlink_parent.join("incoming.tar.gz");

        let err = inspect_restore_archive(&archive_path)
            .expect_err("symlinked archive parent should fail before reading archive");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::Io(
                "restore archive path parent must not be a symlink".to_string()
            )
        );
        assert!(
            fs::symlink_metadata(&symlink_parent)
                .expect("symlink parent metadata should remain")
                .file_type()
                .is_symlink(),
            "restore archive inspection must not replace or follow symlinked archive parents"
        );
        assert!(outside_archive.exists());

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_dir);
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
    fn restore_archive_readers_reject_non_file_data_json_entry() {
        let path = temp_archive_path("symlink-data-json.tar.gz");
        write_archive_with_symlink(
            &path,
            "data.json",
            "uploads/user/image.png",
            &[("uploads/user/image.png", b"png".to_vec())],
        );

        let inspect_err = inspect_restore_archive(&path)
            .expect_err("symlinked data.json entry should not satisfy inspection metadata");
        let payload_err = read_restore_archive_payload(&path)
            .expect_err("symlinked data.json entry should not satisfy payload metadata");
        let import_err = plan_restore_import_from_archive(&path)
            .expect_err("symlinked data.json entry should not satisfy import metadata");

        assert_eq!(inspect_err, RestoreArchiveInspectionError::MissingDataJson);
        assert_eq!(payload_err, RestoreArchiveInspectionError::MissingDataJson);
        assert_eq!(import_err, RestoreArchiveInspectionError::MissingDataJson);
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
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads\\..\\outside.txt".to_string())
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn inspect_and_payload_reject_duplicate_upload_paths() {
        let path = temp_archive_path("duplicate-upload.tar.gz");
        write_archive(
            &path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"first".to_vec()),
                ("uploads/user/image.png", b"second".to_vec()),
            ],
        );

        let inspect_err =
            inspect_restore_archive(&path).expect_err("duplicate upload should fail inspection");
        assert_eq!(
            inspect_err,
            RestoreArchiveInspectionError::DuplicateUploadPath(
                "uploads/user/image.png".to_string()
            )
        );

        let payload_err = read_restore_archive_payload(&path)
            .expect_err("duplicate upload should fail payload extraction");
        assert_eq!(
            payload_err,
            RestoreArchiveInspectionError::DuplicateUploadPath(
                "uploads/user/image.png".to_string()
            )
        );

        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_from_archive_counts_tables_and_rebuild_ids() {
        let path = temp_archive_path("import-plan.tar.gz");
        let character_id = Uuid::new_v4();
        let conversation_id = Uuid::new_v4();
        let data = serde_json::json!({
            "user": {"display_name": "Ada"},
            "user_profiles": [{"id": Uuid::new_v4().to_string()}],
            "ai_characters": [{"id": character_id.to_string()}],
            "conversations": [{
                "id": conversation_id.to_string(),
                "character_id": character_id.to_string()
            }],
            "chat_messages": [
                {
                    "id": Uuid::new_v4().to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "role": "user"
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "role": "assistant",
                    "is_active": false
                }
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
                        row_count: 1,
                    },
                    RestoreImportTableRows {
                        table_name: "conversations".to_string(),
                        row_count: 1,
                    },
                    RestoreImportTableRows {
                        table_name: "chat_messages".to_string(),
                        row_count: 2,
                    },
                ],
                rebuild_character_ids: vec![character_id],
                has_user_metadata: true,
                has_user_profiles: true,
                keep_existing_user_profiles: false,
                normalization: RestoreImportNormalizationPlan {
                    conversation_rows_needing_default_profile: 1,
                    ..empty_normalization_plan()
                },
                model_preset_ids: BTreeSet::new(),
                retained_user_profile_ids: BTreeSet::new(),
            }
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_collects_unique_model_preset_references_without_serializing_them() {
        let first_preset_id = Uuid::new_v4();
        let second_preset_id = Uuid::new_v4();
        let data = json!({
            "prompt_templates": [{
                "id": Uuid::new_v4().to_string(),
                "model_preset_id": first_preset_id.to_string()
            }],
            "prompt_schemes": [{
                "id": Uuid::new_v4().to_string(),
                "model_preset_id": first_preset_id.to_string()
            }],
            "user_model_profiles": [{
                "id": Uuid::new_v4().to_string(),
                "config": {"model_preset_id": second_preset_id.to_string()}
            }, {
                "id": Uuid::new_v4().to_string(),
                "config": {}
            }, {
                "id": Uuid::new_v4().to_string(),
                "config": null
            }, {
                "id": Uuid::new_v4().to_string()
            }]
        });

        let plan = plan_restore_import_from_data_json(data.as_object().expect("object"))
            .expect("model preset references should parse");

        assert_eq!(
            plan.model_preset_ids,
            BTreeSet::from([first_preset_id, second_preset_id])
        );
        assert!(
            serde_json::to_value(&plan)
                .expect("plan should serialize")
                .get("model_preset_ids")
                .is_none(),
            "internal authorization references must not change the public preflight contract"
        );
    }

    #[test]
    fn plan_restore_import_rejects_invalid_model_preset_references() {
        let invalid_values = [
            json!(""),
            json!("not-a-uuid"),
            json!(Uuid::nil().to_string()),
            json!(42),
            json!(true),
            json!([]),
            json!({}),
        ];

        for table_name in ["prompt_templates", "prompt_schemes"] {
            for invalid_value in &invalid_values {
                let mut data = serde_json::Map::new();
                data.insert(
                    table_name.to_string(),
                    json!([{
                        "id": Uuid::new_v4().to_string(),
                        "model_preset_id": invalid_value
                    }]),
                );
                let err = plan_restore_import_from_data_json(&data)
                    .expect_err("invalid prompt model preset reference should fail");
                assert!(
                    err.to_string()
                        .contains(&format!("{table_name}.model_preset_id must be a UUID")),
                    "unexpected error: {err}"
                );
            }
        }

        for invalid_value in &invalid_values {
            let data = json!({
                "user_model_profiles": [{
                    "id": Uuid::new_v4().to_string(),
                    "config": {"model_preset_id": invalid_value}
                }]
            });
            let err = plan_restore_import_from_data_json(data.as_object().expect("object"))
                .expect_err("invalid profile model preset reference should fail");
            assert!(
                err.to_string()
                    .contains("user_model_profiles.config.model_preset_id must be a UUID"),
                "unexpected error: {err}"
            );
        }
    }

    #[test]
    fn plan_restore_import_rejects_non_object_model_profile_config() {
        for config in [json!("preset"), json!(42), json!(true), json!([])] {
            let data = json!({
                "user_model_profiles": [{
                    "id": Uuid::new_v4().to_string(),
                    "config": config
                }]
            });
            let err = plan_restore_import_from_data_json(data.as_object().expect("object"))
                .expect_err("non-object model profile config should fail");
            assert!(
                err.to_string()
                    .contains("user_model_profiles.config must be a JSON object or null"),
                "unexpected error: {err}"
            );
        }
    }

    #[test]
    fn plan_restore_import_collects_retained_user_profile_references() {
        let character_id = Uuid::new_v4();
        let profile_id = Uuid::new_v4();
        let mut conversations = vec![
            json!({
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "user_profile_id": profile_id.to_string()
            }),
            json!({
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "user_profile_id": profile_id.to_string()
            }),
        ];
        for falsey_value in [
            Value::Null,
            json!(""),
            json!(false),
            json!(0),
            json!(0.0),
            json!([]),
            json!({}),
        ] {
            conversations.push(json!({
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "user_profile_id": falsey_value
            }));
        }
        conversations.push(json!({
            "id": Uuid::new_v4().to_string(),
            "character_id": character_id.to_string()
        }));
        let data = json!({
            "ai_characters": [{"id": character_id.to_string()}],
            "conversations": conversations
        });

        let plan = plan_restore_import_from_data_json(data.as_object().expect("object"))
            .expect("retained profile references should parse");

        assert_eq!(plan.retained_user_profile_ids, BTreeSet::from([profile_id]));
        assert!(
            serde_json::to_value(&plan)
                .expect("plan should serialize")
                .get("retained_user_profile_ids")
                .is_none(),
            "internal authorization references must not change the public preflight contract"
        );
    }

    #[test]
    fn plan_restore_import_accepts_archive_closed_user_profile_references() {
        let character_id = Uuid::new_v4();
        let profile_id = Uuid::new_v4();
        let data = json!({
            "user_profiles": [{"id": profile_id.to_string()}],
            "ai_characters": [{"id": character_id.to_string()}],
            "conversations": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "user_profile_id": profile_id.to_string()
            }]
        });

        let plan = plan_restore_import_from_data_json(data.as_object().expect("object"))
            .expect("archive-closed profile references should parse");

        assert!(plan.retained_user_profile_ids.is_empty());
    }

    #[test]
    fn plan_restore_import_rejects_user_profile_references_outside_archive() {
        let character_id = Uuid::new_v4();
        let data = json!({
            "user_profiles": [{"id": Uuid::new_v4().to_string()}],
            "ai_characters": [{"id": character_id.to_string()}],
            "conversations": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "user_profile_id": Uuid::new_v4().to_string()
            }]
        });

        let err = plan_restore_import_from_data_json(data.as_object().expect("object"))
            .expect_err("external profile references must fail");

        assert!(
            err.to_string()
                .contains("references user_profiles outside the archive"),
            "unexpected error: {err}"
        );
    }

    #[test]
    fn plan_restore_import_rejects_invalid_user_profile_references() {
        let invalid_values = [
            json!("not-a-uuid"),
            json!(Uuid::nil().to_string()),
            json!(true),
            json!(1),
            json!(0.5),
            json!(["profile"]),
            json!({"id": "profile"}),
        ];

        for invalid_value in invalid_values {
            let character_id = Uuid::new_v4();
            let data = json!({
                "ai_characters": [{"id": character_id.to_string()}],
                "conversations": [{
                    "id": Uuid::new_v4().to_string(),
                    "character_id": character_id.to_string(),
                    "user_profile_id": invalid_value
                }]
            });
            let err = plan_restore_import_from_data_json(data.as_object().expect("object"))
                .expect_err("invalid profile references must fail");
            assert!(
                err.to_string()
                    .contains("conversations.user_profile_id must be a UUID"),
                "unexpected error: {err}"
            );
        }
    }

    #[test]
    fn plan_restore_import_from_archive_previews_python_row_normalization() {
        let path = temp_archive_path("import-normalization-plan.tar.gz");
        let sticker_with_migration = Uuid::new_v4();
        let sticker_pack_id = Uuid::new_v4();
        let media_asset_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let data = serde_json::json!({
            "user": {
                "username": "ada",
                "timezone": "Asia/Shanghai",
                "display_name": "ignored for restore metadata"
            },
            "sticker_packs": [{"id": sticker_pack_id.to_string()}],
            "media_assets": [{"id": media_asset_id.to_string()}],
            "stickers": [
                {
                    "id": sticker_with_migration.to_string(),
                    "pack_id": sticker_pack_id.to_string(),
                    "media_asset_id": media_asset_id.to_string(),
                    "label": "Happy Cat",
                    "trigger_keywords": "cat, cute",
                    "emotion_tags": "happy"
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "pack_id": sticker_pack_id.to_string(),
                    "media_asset_id": media_asset_id.to_string(),
                    "tags": "already new"
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "pack_id": sticker_pack_id.to_string(),
                    "media_asset_id": media_asset_id.to_string(),
                    "trigger_keywords": "cleanup only"
                }
            ],
            "ai_characters": [
                {
                    "id": character_id.to_string(),
                    "user_profile_id": Uuid::new_v4().to_string(),
                    "diary_profile_id": Uuid::new_v4().to_string()
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "user_profile_id": null
                }
            ],
            "conversations": [
                {
                    "id": Uuid::new_v4().to_string(),
                    "character_id": character_id.to_string(),
                    "user_profile_id": ""
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "character_id": character_id.to_string(),
                    "user_profile_id": null
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "character_id": character_id.to_string()
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "character_id": character_id.to_string(),
                    "user_profile_id": Uuid::new_v4().to_string()
                }
            ],
        });
        write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

        let plan = plan_restore_import_from_archive(&path).expect("import plan should parse");

        assert_eq!(
            plan.normalization,
            RestoreImportNormalizationPlan {
                restorable_user_metadata_fields: vec![
                    "timezone".to_string(),
                    "username".to_string(),
                ],
                sticker_legacy_field_cleanup_rows: 2,
                sticker_tag_migrations: vec![RestoreStickerTagMigrationPlan {
                    row_id: Some(sticker_with_migration.to_string()),
                    planned_tags: "Happy Cat, cat, cute, happy".to_string(),
                }],
                ai_character_profile_fields_to_clear: 3,
                conversation_rows_needing_default_profile: 3,
            }
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_from_archive_preserves_existing_profiles_when_missing() {
        let path = temp_archive_path("import-plan-keep-profiles.tar.gz");
        let conversation_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let unused_character_id = Uuid::new_v4();
        let data = serde_json::json!({
            "user": {"display_name": "Ada"},
            "ai_characters": [
                {"id": character_id.to_string()},
                {"id": unused_character_id.to_string()}
            ],
            "conversations": [{
                "id": conversation_id.to_string(),
                "character_id": character_id.to_string()
            }],
            "chat_messages": [{
                "id": Uuid::new_v4().to_string(),
                "conversation_id": conversation_id.to_string(),
                "role": "user"
            }],
        });
        write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

        let plan = plan_restore_import_from_archive(&path).expect("import plan should parse");

        assert!(!plan.has_user_profiles);
        assert!(plan.keep_existing_user_profiles);
        assert_eq!(
            plan.normalization,
            RestoreImportNormalizationPlan {
                conversation_rows_needing_default_profile: 1,
                ..empty_normalization_plan()
            }
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_accepts_inactive_and_deleted_sibling_alternatives() {
        let path = temp_archive_path("import-plan-message-alternatives.tar.gz");
        let conversation_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let root = Uuid::new_v4();
        let data = json!({
            "ai_characters": [{"id": character_id.to_string()}],
            "conversations": [{
                "id": conversation_id.to_string(),
                "character_id": character_id.to_string()
            }],
            "chat_messages": [
                {
                    "id": root.to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "role": "user"
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "role": "user",
                    "is_active": false
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "role": "user",
                    "is_deleted": true
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "parent_id": root.to_string(),
                    "role": "assistant"
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "parent_id": root.to_string(),
                    "role": "assistant",
                    "is_active": false
                },
                {
                    "id": Uuid::new_v4().to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "parent_id": root.to_string(),
                    "role": "assistant",
                    "is_deleted": true
                }
            ]
        });
        write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

        plan_restore_import_from_archive(&path)
            .expect("inactive and deleted sibling alternatives should be accepted");

        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_accepts_long_forward_parent_chain() {
        let path = temp_archive_path("import-plan-long-message-chain.tar.gz");
        let conversation_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let message_ids = (0..2048).map(|_| Uuid::new_v4()).collect::<Vec<_>>();
        let mut messages = message_ids
            .iter()
            .enumerate()
            .map(|(index, message_id)| {
                let mut message = json!({
                    "id": message_id.to_string(),
                    "conversation_id": conversation_id.to_string(),
                    "role": if index % 2 == 0 { "user" } else { "assistant" }
                });
                if index > 0 {
                    message["parent_id"] = json!(message_ids[index - 1].to_string());
                }
                message
            })
            .collect::<Vec<_>>();
        messages.reverse();
        let data = json!({
            "ai_characters": [{"id": character_id.to_string()}],
            "conversations": [{
                "id": conversation_id.to_string(),
                "character_id": character_id.to_string()
            }],
            "chat_messages": messages
        });
        write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

        plan_restore_import_from_archive(&path)
            .expect("long forward parent chain should be accepted without recursion");

        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn plan_restore_import_accepts_closed_internal_foreign_keys() {
        let conversation_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let message_id = Uuid::new_v4();
        let media_id = Uuid::new_v4();
        let pack_id = Uuid::new_v4();
        let template_id = Uuid::new_v4();
        let prompt_scheme_id = Uuid::new_v4();
        let scheme_id = Uuid::new_v4();
        let table_scheme_id = Uuid::new_v4();
        let moment_id = Uuid::new_v4();
        let data = json!({
            "ai_characters": [{
                "id": character_id.to_string(),
                "prompt_template_id": template_id.to_string(),
                "diary_template_id": template_id.to_string(),
                "moment_template_id": template_id.to_string(),
                "chat_scheme_id": prompt_scheme_id.to_string(),
                "diary_scheme_id": prompt_scheme_id.to_string(),
                "moment_scheme_id": prompt_scheme_id.to_string()
            }, {
                "id": Uuid::new_v4().to_string(),
                "prompt_template_id": null,
                "diary_template_id": null,
                "moment_template_id": null,
                "chat_scheme_id": null,
                "diary_scheme_id": null,
                "moment_scheme_id": null
            }],
            "conversations": [{
                "id": conversation_id.to_string(),
                "character_id": character_id.to_string()
            }],
            "chat_messages": [{
                "id": message_id.to_string(),
                "conversation_id": conversation_id.to_string(),
                "role": "user"
            }],
            "media_assets": [{"id": media_id.to_string()}],
            "sticker_packs": [{"id": pack_id.to_string()}],
            "prompt_templates": [{"id": template_id.to_string()}],
            "prompt_schemes": [{
                "id": prompt_scheme_id.to_string(),
                "template_id": template_id.to_string()
            }, {
                "id": Uuid::new_v4().to_string(),
                "template_id": null
            }, {
                "id": Uuid::new_v4().to_string()
            }],
            "table_fill_schemes": [{"id": scheme_id.to_string()}],
            "table_schemes": [{"id": table_scheme_id.to_string()}],
            "ai_moments": [{
                "id": moment_id.to_string(),
                "character_id": character_id.to_string()
            }],
            "auto_fill_configs": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "scheme_id": scheme_id.to_string(),
                "table_scheme_id": table_scheme_id.to_string()
            }, {
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "scheme_id": null,
                "table_scheme_id": null
            }, {
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "calendar_festival_preferences": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "ai_diary_entries": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_world_anchor": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_mental_state": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_characters": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_tasks": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_chat_summaries": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "conversation_id": conversation_id.to_string()
            }, {
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string(),
                "conversation_id": null
            }, {
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_events": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_generic": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_visibility_config": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "memory_audit_log": [{
                "id": Uuid::new_v4().to_string(),
                "character_id": character_id.to_string()
            }],
            "token_usage_ledger": [{
                "id": Uuid::new_v4().to_string(),
                "conversation_id": conversation_id.to_string()
            }, {
                "id": Uuid::new_v4().to_string(),
                "conversation_id": null
            }, {
                "id": Uuid::new_v4().to_string()
            }],
            "chat_message_assets": [{
                "id": Uuid::new_v4().to_string(),
                "message_id": message_id.to_string(),
                "media_asset_id": media_id.to_string()
            }],
            "stickers": [{
                "id": Uuid::new_v4().to_string(),
                "pack_id": pack_id.to_string(),
                "media_asset_id": media_id.to_string()
            }],
            "prompt_blocks": [{
                "id": Uuid::new_v4().to_string(),
                "template_id": template_id.to_string()
            }],
            "table_fill_scheme_blocks": [{
                "id": Uuid::new_v4().to_string(),
                "scheme_id": scheme_id.to_string()
            }],
            "ai_moment_media": [{
                "id": Uuid::new_v4().to_string(),
                "moment_id": moment_id.to_string(),
                "media_asset_id": media_id.to_string()
            }],
            "ai_moment_interactions": [{
                "id": Uuid::new_v4().to_string(),
                "moment_id": moment_id.to_string()
            }]
        });

        plan_restore_import_from_data_json(data.as_object().expect("object"))
            .expect("archive-internal references should be accepted");
    }

    #[test]
    fn plan_restore_import_rejects_external_internal_foreign_keys() {
        let conversation_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        let message_id = Uuid::new_v4();
        let pack_id = Uuid::new_v4();
        let moment_id = Uuid::new_v4();
        let cases = [
            (
                json!({
                    "conversations": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_characters",
            ),
            (
                json!({
                    "ai_moments": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_characters",
            ),
            (
                json!({
                    "auto_fill_configs": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_characters",
            ),
            (
                json!({
                    "calendar_festival_preferences": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_characters",
            ),
            (
                json!({
                    "ai_diary_entries": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_characters",
            ),
            (
                json!({
                    "memory_generic": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_characters",
            ),
            (
                json!({
                    "ai_characters": [{"id": character_id.to_string()}],
                    "memory_chat_summaries": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": character_id.to_string(),
                        "conversation_id": Uuid::new_v4().to_string()
                    }]
                }),
                "conversations",
            ),
            (
                json!({
                    "ai_characters": [{"id": character_id.to_string()}],
                    "auto_fill_configs": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": character_id.to_string(),
                        "scheme_id": Uuid::new_v4().to_string()
                    }]
                }),
                "table_fill_schemes",
            ),
            (
                json!({
                    "ai_characters": [{"id": character_id.to_string()}],
                    "auto_fill_configs": [{
                        "id": Uuid::new_v4().to_string(),
                        "character_id": character_id.to_string(),
                        "table_scheme_id": Uuid::new_v4().to_string()
                    }]
                }),
                "table_schemes",
            ),
            (
                json!({
                    "token_usage_ledger": [{
                        "id": Uuid::new_v4().to_string(),
                        "conversation_id": Uuid::new_v4().to_string()
                    }]
                }),
                "conversations",
            ),
            (
                json!({
                    "ai_characters": [{
                        "id": Uuid::new_v4().to_string(),
                        "prompt_template_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_templates",
            ),
            (
                json!({
                    "ai_characters": [{
                        "id": Uuid::new_v4().to_string(),
                        "diary_template_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_templates",
            ),
            (
                json!({
                    "ai_characters": [{
                        "id": Uuid::new_v4().to_string(),
                        "moment_template_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_templates",
            ),
            (
                json!({
                    "ai_characters": [{
                        "id": Uuid::new_v4().to_string(),
                        "chat_scheme_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_schemes",
            ),
            (
                json!({
                    "ai_characters": [{
                        "id": Uuid::new_v4().to_string(),
                        "diary_scheme_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_schemes",
            ),
            (
                json!({
                    "ai_characters": [{
                        "id": Uuid::new_v4().to_string(),
                        "moment_scheme_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_schemes",
            ),
            (
                json!({
                    "prompt_schemes": [{
                        "id": Uuid::new_v4().to_string(),
                        "template_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_templates",
            ),
            (
                json!({
                    "chat_message_assets": [{
                        "id": Uuid::new_v4().to_string(),
                        "message_id": Uuid::new_v4().to_string()
                    }]
                }),
                "chat_messages",
            ),
            (
                json!({
                    "ai_characters": [{"id": character_id.to_string()}],
                    "conversations": [{
                        "id": conversation_id.to_string(),
                        "character_id": character_id.to_string()
                    }],
                    "chat_messages": [{
                        "id": message_id.to_string(),
                        "conversation_id": conversation_id.to_string(),
                        "role": "user"
                    }],
                    "chat_message_assets": [{
                        "id": Uuid::new_v4().to_string(),
                        "message_id": message_id.to_string(),
                        "media_asset_id": Uuid::new_v4().to_string()
                    }]
                }),
                "media_assets",
            ),
            (
                json!({
                    "stickers": [{
                        "id": Uuid::new_v4().to_string(),
                        "pack_id": Uuid::new_v4().to_string()
                    }]
                }),
                "sticker_packs",
            ),
            (
                json!({
                    "sticker_packs": [{"id": pack_id.to_string()}],
                    "stickers": [{
                        "id": Uuid::new_v4().to_string(),
                        "pack_id": pack_id.to_string(),
                        "media_asset_id": Uuid::new_v4().to_string()
                    }]
                }),
                "media_assets",
            ),
            (
                json!({
                    "prompt_blocks": [{
                        "id": Uuid::new_v4().to_string(),
                        "template_id": Uuid::new_v4().to_string()
                    }]
                }),
                "prompt_templates",
            ),
            (
                json!({
                    "table_fill_scheme_blocks": [{
                        "id": Uuid::new_v4().to_string(),
                        "scheme_id": Uuid::new_v4().to_string()
                    }]
                }),
                "table_fill_schemes",
            ),
            (
                json!({
                    "ai_moment_media": [{
                        "id": Uuid::new_v4().to_string(),
                        "moment_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_moments",
            ),
            (
                json!({
                    "ai_characters": [{"id": character_id.to_string()}],
                    "ai_moments": [{
                        "id": moment_id.to_string(),
                        "character_id": character_id.to_string()
                    }],
                    "ai_moment_media": [{
                        "id": Uuid::new_v4().to_string(),
                        "moment_id": moment_id.to_string(),
                        "media_asset_id": Uuid::new_v4().to_string()
                    }]
                }),
                "media_assets",
            ),
            (
                json!({
                    "ai_moment_interactions": [{
                        "id": Uuid::new_v4().to_string(),
                        "moment_id": Uuid::new_v4().to_string()
                    }]
                }),
                "ai_moments",
            ),
        ];

        for (data, parent_table) in cases {
            let err = plan_restore_import_from_data_json(data.as_object().expect("object"))
                .expect_err("external internal foreign key should be rejected");
            assert!(
                matches!(err, RestoreArchiveInspectionError::InvalidImportGraph(_)),
                "unexpected error: {err}"
            );
            assert!(
                err.to_string()
                    .contains(&format!("references {parent_table} outside the archive")),
                "unexpected error: {err}"
            );
        }

        for child_table in [
            "memory_world_anchor",
            "memory_mental_state",
            "memory_characters",
            "memory_tasks",
            "memory_chat_summaries",
            "memory_events",
            "memory_visibility_config",
            "memory_audit_log",
        ] {
            let mut data = serde_json::Map::new();
            data.insert(
                child_table.to_string(),
                json!([{
                    "id": Uuid::new_v4().to_string(),
                    "character_id": Uuid::new_v4().to_string()
                }]),
            );

            let err = plan_restore_import_from_data_json(&data)
                .expect_err("external memory character should be rejected");
            assert!(
                matches!(err, RestoreArchiveInspectionError::InvalidImportGraph(_)),
                "unexpected {child_table} error: {err}"
            );
            assert!(
                err.to_string()
                    .contains("references ai_characters outside the archive"),
                "unexpected {child_table} error: {err}"
            );
        }
    }

    #[test]
    fn plan_restore_import_rejects_invalid_optional_internal_foreign_keys() {
        let character_id = Uuid::new_v4();
        let invalid_values = [
            json!(""),
            json!("not-a-uuid"),
            json!(Uuid::nil().to_string()),
            json!(42),
            json!(true),
            json!([]),
            json!({}),
        ];
        let optional_fields = [
            ("memory_chat_summaries", "conversation_id"),
            ("auto_fill_configs", "scheme_id"),
            ("auto_fill_configs", "table_scheme_id"),
            ("token_usage_ledger", "conversation_id"),
            ("ai_characters", "prompt_template_id"),
            ("ai_characters", "diary_template_id"),
            ("ai_characters", "moment_template_id"),
            ("ai_characters", "chat_scheme_id"),
            ("ai_characters", "diary_scheme_id"),
            ("ai_characters", "moment_scheme_id"),
            ("prompt_schemes", "template_id"),
        ];
        for (child_table, field_name) in optional_fields {
            for invalid_value in &invalid_values {
                let mut child_row = json!({
                    "id": Uuid::new_v4().to_string(),
                    "character_id": character_id.to_string()
                });
                child_row
                    .as_object_mut()
                    .expect("child row object")
                    .insert(field_name.to_owned(), invalid_value.clone());
                let mut data = serde_json::Map::new();
                data.insert(
                    "ai_characters".to_owned(),
                    json!([{"id": character_id.to_string()}]),
                );
                data.insert(
                    child_table.to_owned(),
                    serde_json::Value::Array(vec![child_row]),
                );

                let err = plan_restore_import_from_data_json(&data)
                    .expect_err("invalid optional internal foreign key should be rejected");
                assert!(matches!(
                    err,
                    RestoreArchiveInspectionError::InvalidImportGraph(_)
                ));
                assert!(
                    err.to_string()
                        .contains(&format!("{child_table}.{field_name} must be a UUID"))
                );
            }
        }
    }

    #[test]
    fn plan_restore_import_rejects_invalid_character_ids_without_conversations() {
        let duplicate_id = Uuid::new_v4();
        let cases = [
            json!({"ai_characters": [{}]}),
            json!({"ai_characters": [{"id": "not-a-uuid"}]}),
            json!({"ai_characters": [{"id": Uuid::nil().to_string()}]}),
            json!({
                "ai_characters": [
                    {"id": duplicate_id.to_string()},
                    {"id": duplicate_id.to_string()}
                ]
            }),
        ];

        for data in cases {
            let err = plan_restore_import_from_data_json(data.as_object().expect("object"))
                .expect_err("invalid character ids should be rejected without conversations");
            assert!(
                matches!(err, RestoreArchiveInspectionError::InvalidImportGraph(_)),
                "unexpected error: {err}"
            );
            assert!(err.to_string().contains("ai_characters"));
        }
    }

    #[test]
    fn plan_restore_import_rejects_invalid_message_graphs() {
        let first_conversation = Uuid::new_v4();
        let second_conversation = Uuid::new_v4();
        let root = Uuid::new_v4();
        let child = Uuid::new_v4();
        let cases = [
            (
                json!({
                    "conversations": [{"id": first_conversation.to_string()}],
                    "chat_messages": [{
                        "id": child.to_string(),
                        "conversation_id": second_conversation.to_string()
                    }]
                }),
                "conversation outside the archive",
            ),
            (
                json!({
                    "conversations": [{"id": first_conversation.to_string()}],
                    "chat_messages": [{
                        "id": child.to_string(),
                        "conversation_id": first_conversation.to_string(),
                        "parent_id": root.to_string()
                    }]
                }),
                "parent outside the archive",
            ),
            (
                json!({
                    "conversations": [
                        {"id": first_conversation.to_string()},
                        {"id": second_conversation.to_string()}
                    ],
                    "chat_messages": [
                        {
                            "id": root.to_string(),
                            "conversation_id": first_conversation.to_string()
                        },
                        {
                            "id": child.to_string(),
                            "conversation_id": second_conversation.to_string(),
                            "parent_id": root.to_string()
                        }
                    ]
                }),
                "parent from another conversation",
            ),
            (
                json!({
                    "conversations": [
                        {"id": first_conversation.to_string()},
                        {"id": first_conversation.to_string()}
                    ]
                }),
                "duplicate conversation id",
            ),
            (
                json!({
                    "conversations": [{"id": first_conversation.to_string()}],
                    "chat_messages": [
                        {
                            "id": root.to_string(),
                            "conversation_id": first_conversation.to_string()
                        },
                        {
                            "id": root.to_string(),
                            "conversation_id": first_conversation.to_string()
                        }
                    ]
                }),
                "duplicate message id",
            ),
            (
                json!({
                    "conversations": [{"id": first_conversation.to_string()}],
                    "chat_messages": [{
                        "id": root.to_string(),
                        "conversation_id": first_conversation.to_string(),
                        "parent_id": root.to_string(),
                        "role": "user"
                    }]
                }),
                "parent graph contains a cycle",
            ),
            (
                json!({
                    "conversations": [{"id": first_conversation.to_string()}],
                    "chat_messages": [{
                        "id": root.to_string(),
                        "conversation_id": first_conversation.to_string(),
                        "parent_id": root.to_string(),
                        "role": "user",
                        "is_active": false
                    }]
                }),
                "parent graph contains a cycle",
            ),
            (
                json!({
                    "conversations": [{"id": first_conversation.to_string()}],
                    "chat_messages": [{
                        "id": root.to_string(),
                        "conversation_id": first_conversation.to_string(),
                        "parent_id": root.to_string(),
                        "role": "user",
                        "is_deleted": true
                    }]
                }),
                "parent graph contains a cycle",
            ),
            (
                json!({
                    "conversations": [{"id": first_conversation.to_string()}],
                    "chat_messages": [
                        {
                            "id": root.to_string(),
                            "conversation_id": first_conversation.to_string(),
                            "parent_id": child.to_string(),
                            "role": "user",
                            "is_active": false
                        },
                        {
                            "id": child.to_string(),
                            "conversation_id": first_conversation.to_string(),
                            "parent_id": root.to_string(),
                            "role": "assistant",
                            "is_deleted": true
                        }
                    ]
                }),
                "parent graph contains a cycle",
            ),
            (
                {
                    let third = Uuid::new_v4();
                    json!({
                        "conversations": [{"id": first_conversation.to_string()}],
                        "chat_messages": [
                            {
                                "id": third.to_string(),
                                "conversation_id": first_conversation.to_string(),
                                "parent_id": root.to_string(),
                                "role": "user"
                            },
                            {
                                "id": root.to_string(),
                                "conversation_id": first_conversation.to_string(),
                                "parent_id": child.to_string(),
                                "role": "assistant",
                                "is_active": false
                            },
                            {
                                "id": child.to_string(),
                                "conversation_id": first_conversation.to_string(),
                                "parent_id": third.to_string(),
                                "role": "user",
                                "is_deleted": true
                            }
                        ]
                    })
                },
                "parent graph contains a cycle",
            ),
            (
                json!({
                    "conversations": [{
                        "id": first_conversation.to_string(),
                        "active_message_id": root.to_string()
                    }],
                    "chat_messages": []
                }),
                "invalid active_message_id",
            ),
            (
                json!({
                    "conversations": [{
                        "id": first_conversation.to_string(),
                        "active_message_id": root.to_string()
                    }],
                    "chat_messages": [{
                        "id": root.to_string(),
                        "conversation_id": second_conversation.to_string()
                    }]
                }),
                "outside the archive",
            ),
        ];

        for (index, (data, expected_error)) in cases.into_iter().enumerate() {
            let path = temp_archive_path(&format!("invalid-message-graph-{index}.tar.gz"));
            write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

            let error = plan_restore_import_from_archive(&path)
                .expect_err("invalid message graph should fail before restore execution");

            assert!(error.to_string().contains(expected_error));
            let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
        }
    }

    #[test]
    fn plan_restore_import_rejects_invalid_message_roles() {
        let conversation_id = Uuid::new_v4();
        let cases = [
            json!({}),
            json!({"role": null}),
            json!({"role": 1}),
            json!({"role": ""}),
            json!({"role": "tool"}),
            json!({"role": "tool", "is_deleted": true}),
            json!({"role": "User"}),
            json!({"role": " user"}),
        ];

        for (index, extra) in cases.into_iter().enumerate() {
            let path = temp_archive_path(&format!("invalid-message-role-{index}.tar.gz"));
            let mut message = json!({
                "id": Uuid::new_v4().to_string(),
                "conversation_id": conversation_id.to_string()
            });
            message
                .as_object_mut()
                .expect("message should be an object")
                .extend(
                    extra
                        .as_object()
                        .expect("extra should be an object")
                        .clone(),
                );
            let data = json!({
                "conversations": [{"id": conversation_id.to_string()}],
                "chat_messages": [message]
            });
            write_archive(&path, &[("data.json", serde_json::to_vec(&data).unwrap())]);

            let error = plan_restore_import_from_archive(&path)
                .expect_err("invalid message role should fail before restore execution");

            assert!(
                error
                    .to_string()
                    .contains("chat_messages.role must be 'user', 'assistant', or 'system'")
            );
            let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
        }
    }

    #[test]
    fn plan_restore_import_rejects_legacy_archives_without_explicit_conversion() {
        let data = json!({
            "conversations": [],
            "chat_messages": []
        });

        let error = plan_restore_import_from_data_json_impl(
            data.as_object().expect("backup data should be an object"),
        )
        .expect_err("an unversioned archive must not be guessed as the current format");

        assert!(error.to_string().contains("explicit legacy importer"));
    }

    #[test]
    fn plan_restore_import_rejects_invalid_structured_message_payloads() {
        let conversation_id = Uuid::new_v4();
        let invalid_fields = [
            ("parts", json!("plain text"), "parts must be an array"),
            ("status", json!("done"), "status is invalid"),
            ("format_version", json!(2), "format_version must be"),
            ("metadata", json!([]), "metadata must be a JSON object"),
        ];

        for (field, invalid_value, expected_error) in invalid_fields {
            let mut message = json!({
                "id": Uuid::new_v4().to_string(),
                "conversation_id": conversation_id.to_string(),
                "parent_id": null,
                "role": "user",
                "parts": [{"type": "text", "text": "hello"}],
                "metadata": {},
                "status": "complete",
                "format_version": CHAT_BACKUP_FORMAT_VERSION
            });
            message
                .as_object_mut()
                .expect("message should be an object")
                .insert(field.to_string(), invalid_value);
            let data = json!({
                "chat_format_version": CHAT_BACKUP_FORMAT_VERSION,
                "conversations": [{"id": conversation_id.to_string()}],
                "chat_messages": [message]
            });

            let error = plan_restore_import_from_data_json_impl(
                data.as_object().expect("backup data should be an object"),
            )
            .expect_err("invalid structured message payload must be rejected");

            assert!(
                error.to_string().contains(expected_error),
                "unexpected validation error for {field}: {error}"
            );
        }
    }

    #[test]
    fn plan_restore_import_from_archive_rejects_non_array_import_table() {
        let path = temp_archive_path("import-plan-bad-table.tar.gz");
        write_archive(
            &path,
            &[(
                "data.json",
                serde_json::to_vec(&serde_json::json!({
                    "chat_messages": {"id": Uuid::new_v4().to_string()}
                }))
                .unwrap(),
            )],
        );

        let err = plan_restore_import_from_archive(&path)
            .expect_err("non-array import table should fail");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::InvalidDataTableRows("chat_messages".to_string())
        );
        let _ = fs::remove_dir_all(path.parent().expect("parent dir"));
    }

    #[test]
    fn restore_import_table_names_use_current_python_schema_table_names() {
        assert!(RESTORE_IMPORT_TABLES.contains(&"memory_audit_log"));
        assert!(RESTORE_IMPORT_TABLES.contains(&"memory_generic"));
        assert!(
            !RESTORE_IMPORT_TABLES.contains(&"memory_audit_logs"),
            "restore import table list should not include stale memory audit table name"
        );
    }

    #[test]
    fn restore_no_replace_move_refuses_existing_file_target() {
        let root = std::env::temp_dir().join(format!(
            "blackbox-restore-no-replace-file-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&root).expect("temp root should exist");
        let source = root.join("source.txt");
        let target = root.join("target.txt");
        fs::write(&source, b"source").expect("source file should exist");
        fs::write(&target, b"target").expect("target file should exist");

        let error = rename_restore_path_no_replace(&source, &target)
            .expect_err("no-replace restore move should reject existing file target");

        assert_eq!(error.kind(), std::io::ErrorKind::AlreadyExists);
        assert_eq!(
            fs::read(&source).expect("source should remain after refused move"),
            b"source"
        );
        assert_eq!(
            fs::read(&target).expect("target should remain after refused move"),
            b"target"
        );

        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn restore_no_replace_move_refuses_existing_directory_target() {
        let root = std::env::temp_dir().join(format!(
            "blackbox-restore-no-replace-directory-{}",
            Uuid::new_v4()
        ));
        let source = root.join("source-dir");
        let target = root.join("target-dir");
        fs::create_dir_all(&source).expect("source dir should exist");
        fs::create_dir_all(&target).expect("target dir should exist");
        fs::write(source.join("source.txt"), b"source").expect("source content should exist");

        let error = rename_restore_path_no_replace(&source, &target)
            .expect_err("no-replace restore move should reject existing directory target");

        assert_eq!(error.kind(), std::io::ErrorKind::AlreadyExists);
        assert!(
            source.join("source.txt").exists(),
            "source directory must remain after refused restore move"
        );
        assert!(
            !target.join("source.txt").exists(),
            "existing target directory must not be replaced by source contents"
        );

        let _ = fs::remove_dir_all(&root);
    }

    #[test]
    fn plan_restore_archive_preflight_reports_upload_replace_without_mutating_uploads() {
        let path = temp_archive_path("preflight-replace.tar.gz");
        let character_id = Uuid::new_v4();
        let conversation_id = Uuid::new_v4();
        write_archive(
            &path,
            &[
                (
                    "data.json",
                    serde_json::to_vec(&json!({
                        "user": {"display_name": "Ada"},
                        "ai_characters": [{"id": character_id.to_string()}],
                        "conversations": [{
                            "id": conversation_id.to_string(),
                            "character_id": character_id.to_string()
                        }],
                        "chat_messages": [{
                            "id": Uuid::new_v4().to_string(),
                            "conversation_id": conversation_id.to_string(),
                            "role": "user"
                        }],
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
                    "chat_format_version".to_string(),
                    "chat_messages".to_string(),
                    "conversations".to_string(),
                    "user".to_string(),
                ],
                upload_file_entries: vec!["uploads/user/image.png".to_string()],
                import_table_rows: vec![
                    RestoreImportTableRows {
                        table_name: "ai_characters".to_string(),
                        row_count: 1,
                    },
                    RestoreImportTableRows {
                        table_name: "conversations".to_string(),
                        row_count: 1,
                    },
                    RestoreImportTableRows {
                        table_name: "chat_messages".to_string(),
                        row_count: 1,
                    },
                ],
                rebuild_character_ids: vec![character_id],
                has_user_metadata: true,
                has_user_profiles: false,
                keep_existing_user_profiles: true,
                normalization: RestoreImportNormalizationPlan {
                    conversation_rows_needing_default_profile: 1,
                    ..empty_normalization_plan()
                },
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
        let conversation_id = Uuid::new_v4();
        let character_id = Uuid::new_v4();
        write_archive(
            &path,
            &[(
                "data.json",
                serde_json::to_vec(&json!({
                    "ai_characters": [{"id": character_id.to_string()}],
                    "conversations": [{
                        "id": conversation_id.to_string(),
                        "character_id": character_id.to_string()
                    }],
                    "chat_messages": [{
                        "id": Uuid::new_v4().to_string(),
                        "conversation_id": conversation_id.to_string(),
                        "role": "user"
                    }],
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

    #[cfg(unix)]
    #[test]
    fn restore_preflight_and_rollback_treat_uploads_root_symlink_as_not_replaceable() {
        let path = temp_archive_path("preflight-uploads-root-symlink.tar.gz");
        write_archive(
            &path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        let outside_uploads = std::env::temp_dir().join(format!(
            "blackbox-restore-preflight-uploads-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&outside_uploads).expect("outside uploads target should exist");
        fs::write(outside_uploads.join("old.txt"), b"outside-old")
            .expect("outside upload should be written");
        std::os::unix::fs::symlink(&outside_uploads, &uploads_dir)
            .expect("uploads symlink should be created");

        let preflight = plan_restore_archive_preflight(&path, &uploads_dir)
            .expect("preflight should parse archive without following uploads symlink");
        let rollback_plan = plan_restore_upload_rollback_discoverability(&path, &uploads_dir)
            .expect("rollback discoverability should not follow uploads symlink root");

        assert_eq!(
            preflight.upload_file_entries,
            vec!["uploads/user/image.png"]
        );
        assert!(
            !preflight.upload_stage_would_replace_existing,
            "preflight must match stage helper no-follow behavior for symlinked uploads root"
        );
        assert_eq!(
            rollback_plan.archive_upload_file_entries,
            vec!["uploads/user/image.png"]
        );
        assert!(
            rollback_plan.existing_upload_file_entries.is_empty(),
            "rollback discoverability must not list files through a symlinked uploads root"
        );
        assert!(
            !rollback_plan.upload_stage_would_replace_existing,
            "rollback plan must not report a replaceable uploads root that stage helper rejects"
        );
        assert!(
            fs::symlink_metadata(&uploads_dir)
                .expect("uploads symlink should remain")
                .file_type()
                .is_symlink(),
            "planning must not remove or follow a symlinked uploads root"
        );
        assert_eq!(
            fs::read(outside_uploads.join("old.txt")).expect("outside old upload should survive"),
            b"outside-old"
        );

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_uploads);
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
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads\\..\\outside.txt".to_string())
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn restore_rollback_plan_lists_uploads_without_mutation() {
        let path = temp_archive_path("rollback-discoverability.tar.gz");
        write_archive(
            &path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/new-image.png", b"new-image".to_vec()),
                ("uploads/user/nested/new-file.txt", b"new-nested".to_vec()),
            ],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(uploads_dir.join("user/nested")).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        fs::write(uploads_dir.join("user/nested/old-file.txt"), b"old-nested")
            .expect("old nested upload should write");

        let plan = plan_restore_upload_rollback_discoverability(&path, &uploads_dir)
            .expect("rollback discoverability should plan without mutation");

        assert_eq!(
            plan,
            RestoreUploadRollbackDiscoverabilityPlan {
                archive_upload_file_entries: vec![
                    "uploads/user/nested/new-file.txt".to_string(),
                    "uploads/user/new-image.png".to_string(),
                ],
                existing_upload_file_entries: vec![
                    "uploads/old.txt".to_string(),
                    "uploads/user/nested/old-file.txt".to_string(),
                ],
                upload_stage_would_replace_existing: true,
                stop_line: super::RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE.to_string(),
            }
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("existing upload should survive"),
            b"old"
        );
        assert_eq!(
            fs::read(uploads_dir.join("user/nested/old-file.txt"))
                .expect("existing nested upload should survive"),
            b"old-nested"
        );
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn restore_rollback_impact_classifies_archive_overlap_new_and_removed_uploads() {
        let path = temp_archive_path("rollback-impact.tar.gz");
        write_archive(
            &path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/shared.png", b"new-shared".to_vec()),
                ("uploads/user/new-image.png", b"new-image".to_vec()),
                ("uploads/user/nested/new-file.txt", b"new-nested".to_vec()),
            ],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(uploads_dir.join("user/nested")).expect("uploads dir should exist");
        fs::write(uploads_dir.join("shared.png"), b"old-shared")
            .expect("shared upload should write");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        fs::write(uploads_dir.join("user/nested/old-file.txt"), b"old-nested")
            .expect("old nested upload should write");
        let discoverability = plan_restore_upload_rollback_discoverability(&path, &uploads_dir)
            .expect("rollback discoverability should plan without mutation");

        let impact = plan_restore_upload_rollback_impact(&discoverability)
            .expect("rollback impact should classify safe discoverability");

        assert_eq!(
            impact.archive_upload_file_entries,
            vec![
                "uploads/shared.png".to_string(),
                "uploads/user/nested/new-file.txt".to_string(),
                "uploads/user/new-image.png".to_string(),
            ]
        );
        assert_eq!(
            impact.existing_upload_file_entries,
            vec![
                "uploads/old.txt".to_string(),
                "uploads/shared.png".to_string(),
                "uploads/user/nested/old-file.txt".to_string(),
            ]
        );
        assert_eq!(
            impact.archive_uploads_replacing_existing_entries,
            vec!["uploads/shared.png".to_string()]
        );
        assert_eq!(
            impact.archive_uploads_new_entries,
            vec![
                "uploads/user/nested/new-file.txt".to_string(),
                "uploads/user/new-image.png".to_string(),
            ]
        );
        assert_eq!(
            impact.existing_uploads_not_in_archive_entries,
            vec![
                "uploads/old.txt".to_string(),
                "uploads/user/nested/old-file.txt".to_string(),
            ]
        );
        assert!(impact.upload_stage_would_replace_existing);
        assert!(impact.impact_classification_ready);
        assert_eq!(
            impact.rollback_discoverability_stop_line,
            super::RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE
        );
        assert_eq!(impact.stop_line, RESTORE_UPLOAD_ROLLBACK_IMPACT_STOP_LINE);
        assert!(
            impact
                .stop_line
                .contains("non-mutating pre-stage classification proof only")
        );
        assert!(impact.stop_line.contains("does not execute restore/import"));
        assert!(impact.stop_line.contains("rollback-after-effects"));
        assert!(impact.stop_line.contains("storage/artifact handoff"));
        assert!(impact.stop_line.contains("broad /api cutover"));
        assert!(impact.stop_line.contains("Python retirement"));
        assert_eq!(
            fs::read(uploads_dir.join("shared.png")).expect("shared upload should survive"),
            b"old-shared"
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn restore_rollback_impact_fail_closes_on_invalid_discoverability() {
        let duplicate = RestoreUploadRollbackDiscoverabilityPlan {
            archive_upload_file_entries: vec![
                "uploads/image.png".to_string(),
                "uploads/image.png".to_string(),
            ],
            existing_upload_file_entries: vec![],
            upload_stage_would_replace_existing: false,
            stop_line: super::RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE.to_string(),
        };
        let duplicate_error = plan_restore_upload_rollback_impact(&duplicate)
            .expect_err("duplicate archive entries should fail closed");
        assert_eq!(
            duplicate_error,
            RestoreArchiveInspectionError::DuplicateUploadPath("uploads/image.png".to_string())
        );

        let unsafe_existing = RestoreUploadRollbackDiscoverabilityPlan {
            archive_upload_file_entries: vec!["uploads/image.png".to_string()],
            existing_upload_file_entries: vec!["uploads/../outside.txt".to_string()],
            upload_stage_would_replace_existing: true,
            stop_line: super::RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE.to_string(),
        };
        let unsafe_error = plan_restore_upload_rollback_impact(&unsafe_existing)
            .expect_err("unsafe existing entries should fail closed");
        assert_eq!(
            unsafe_error,
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads/../outside.txt".to_string())
        );

        let wrong_stop_line = RestoreUploadRollbackDiscoverabilityPlan {
            archive_upload_file_entries: vec!["uploads/image.png".to_string()],
            existing_upload_file_entries: vec![],
            upload_stage_would_replace_existing: false,
            stop_line: "handoff complete".to_string(),
        };
        let stop_line_error = plan_restore_upload_rollback_impact(&wrong_stop_line)
            .expect_err("wrong rollback stop line should fail closed");
        assert_eq!(
            stop_line_error,
            RestoreArchiveInspectionError::Io(
                "restore rollback discoverability stop_line mismatch".to_string()
            )
        );
    }

    #[test]
    fn materializes_restore_artifact_cleanup_evidence_as_partial_matrix_entry() {
        let path = temp_archive_path("restore-artifact-evidence.tar.gz");
        let character_id = Uuid::new_v4();
        let conversation_id = Uuid::new_v4();
        write_archive(
            &path,
            &[
                (
                    "data.json",
                    serde_json::to_vec(&json!({
                        "ai_characters": [{"id": character_id.to_string()}],
                        "conversations": [{
                            "id": conversation_id.to_string(),
                            "character_id": character_id.to_string()
                        }],
                        "chat_messages": [{
                            "id": Uuid::new_v4().to_string(),
                            "conversation_id": conversation_id.to_string(),
                            "role": "user"
                        }],
                    }))
                    .expect("json bytes"),
                ),
                ("uploads/user/new-image.png", b"new-image".to_vec()),
            ],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let preflight = plan_restore_archive_preflight(&path, &uploads_dir)
            .expect("preflight should parse archive");
        let rollback_discoverability =
            plan_restore_upload_rollback_discoverability(&path, &uploads_dir)
                .expect("rollback discoverability should plan");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");
        let stage_result = stage_restore_upload_files(&path, &uploads_dir, &stage_dir, &backup_dir)
            .expect("restore uploads should stage");
        let post_stage_visibility =
            plan_restore_upload_post_stage_visibility(&stage_result, &uploads_dir)
                .expect("post-stage visibility should plan");

        let evidence =
            materialize_restore_artifact_cleanup_evidence(&RestoreArtifactCleanupEvidenceRequest {
                archive_filename: "restore-artifact-evidence.tar.gz".to_string(),
                archive_size_bytes: fs::metadata(&path)
                    .expect("archive metadata should exist")
                    .len() as i64,
                preflight,
                rollback_discoverability,
                post_stage_visibility: Some(post_stage_visibility),
            })
            .expect("restore artifact evidence should materialize");

        assert_eq!(
            evidence.archive_filename,
            "restore-artifact-evidence.tar.gz"
        );
        assert!(evidence.archive_size_bytes > 0);
        assert_eq!(evidence.import_table_count, 3);
        assert_eq!(evidence.upload_file_count, 1);
        assert_eq!(evidence.rollback_existing_upload_count, 1);
        assert_eq!(evidence.staged_upload_file_count, 1);
        assert_eq!(evidence.visible_upload_file_count, 1);
        assert!(evidence.post_stage_visibility_ready);
        assert_eq!(
            evidence.post_stage_visibility_stop_line.as_deref(),
            Some(super::RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE)
        );
        assert!(evidence.rust_write_ready);
        assert!(evidence.rust_discover_or_serve_ready);
        assert!(!evidence.cleanup_handoff_ready);
        assert_eq!(
            evidence.partial_observation.observation.artifact_class,
            "restore_artifact"
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .rust_write_evidence_ref
                .contains("restore_archive:restore-artifact-evidence.tar.gz")
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .rust_discover_or_serve_evidence_ref
                .contains("restore_preflight:restore-artifact-evidence.tar.gz:tables=3")
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .rust_discover_or_serve_evidence_ref
                .contains("post_stage_visible=1:ready=true")
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .old_owner_stop_writing_evidence_ref
                .is_empty()
        );
        assert!(!evidence.partial_observation.old_owner_stop_writing_ready);
        assert!(!evidence.partial_observation.cleanup_handoff_ready);
        assert_eq!(
            evidence.rollback_discoverability_stop_line,
            super::RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE
        );
        assert!(
            evidence
                .rollback_discoverability_stop_line
                .contains("does not execute restore/import")
        );
        assert!(
            evidence
                .owner_boundary
                .contains("Python restore/storage cleanup authority")
        );
        assert_eq!(
            evidence.stop_line,
            RESTORE_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE
        );
        assert!(evidence.stop_line.contains("restore/import execution"));
        assert!(evidence.stop_line.contains("old-owner stop-writing"));
        assert!(evidence.stop_line.contains("storage/artifact handoff"));
        assert!(evidence.stop_line.contains("Python retirement"));
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn rejects_restore_artifact_cleanup_evidence_without_valid_archive_or_preflight() {
        let base_preflight = RestoreArchivePreflight {
            data_json_tables: vec!["chat_messages".to_string()],
            upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            import_table_rows: vec![RestoreImportTableRows {
                table_name: "chat_messages".to_string(),
                row_count: 1,
            }],
            rebuild_character_ids: vec![],
            has_user_metadata: false,
            has_user_profiles: false,
            keep_existing_user_profiles: true,
            normalization: empty_normalization_plan(),
            upload_stage_would_replace_existing: true,
        };
        let base_rollback = RestoreUploadRollbackDiscoverabilityPlan {
            archive_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            existing_upload_file_entries: vec!["uploads/old.txt".to_string()],
            upload_stage_would_replace_existing: true,
            stop_line: super::RESTORE_ROLLBACK_DISCOVERABILITY_STOP_LINE.to_string(),
        };
        let base_post_stage_visibility = RestoreUploadPostStageVisibilityPlan {
            staged_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            visible_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
            missing_visible_staged_upload_entries: vec![],
            unexpected_visible_upload_entries: vec![],
            stage_result_visibility_ready: true,
            replaced_existing_uploads: true,
            stop_line: super::RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE.to_string(),
        };
        let base_request = RestoreArtifactCleanupEvidenceRequest {
            archive_filename: "restore-artifact.tar.gz".to_string(),
            archive_size_bytes: 2048,
            preflight: base_preflight,
            rollback_discoverability: base_rollback,
            post_stage_visibility: Some(base_post_stage_visibility),
        };

        let mut wrong_extension = base_request.clone();
        wrong_extension.archive_filename = "restore-artifact.zip".to_string();
        let wrong_extension_error = materialize_restore_artifact_cleanup_evidence(&wrong_extension)
            .expect_err("non tarball restore archive should fail");
        assert_eq!(
            wrong_extension_error,
            "restore artifact archive_filename must end with .tar.gz"
        );

        let mut nested_path = base_request.clone();
        nested_path.archive_filename = "../restore-artifact.tar.gz".to_string();
        let nested_path_error = materialize_restore_artifact_cleanup_evidence(&nested_path)
            .expect_err("restore archive evidence should reject path-shaped names");
        assert_eq!(
            nested_path_error,
            "restore artifact archive_filename must be a basename .tar.gz"
        );

        let mut empty_file = base_request.clone();
        empty_file.archive_size_bytes = 0;
        let empty_file_error = materialize_restore_artifact_cleanup_evidence(&empty_file)
            .expect_err("empty restore archive should fail");
        assert_eq!(
            empty_file_error,
            "restore artifact archive_size_bytes must be positive"
        );

        let mut empty_preflight = base_request.clone();
        empty_preflight.preflight.import_table_rows.clear();
        empty_preflight.preflight.upload_file_entries.clear();
        empty_preflight
            .rollback_discoverability
            .archive_upload_file_entries
            .clear();
        let empty_preflight_error = materialize_restore_artifact_cleanup_evidence(&empty_preflight)
            .expect_err("restore evidence should require preflight signals");
        assert_eq!(
            empty_preflight_error,
            "restore artifact preflight must include import tables or upload files"
        );

        let mut stop_line_mismatch = base_request.clone();
        stop_line_mismatch.rollback_discoverability.stop_line = "handoff complete".to_string();
        let stop_line_error = materialize_restore_artifact_cleanup_evidence(&stop_line_mismatch)
            .expect_err("wrong rollback stop line should fail");
        assert_eq!(
            stop_line_error,
            "restore artifact rollback discoverability stop_line mismatch"
        );

        let mut unsafe_preflight_upload = base_request.clone();
        unsafe_preflight_upload.preflight.upload_file_entries =
            vec!["uploads/user/../escape.png".to_string()];
        unsafe_preflight_upload
            .rollback_discoverability
            .archive_upload_file_entries = unsafe_preflight_upload
            .preflight
            .upload_file_entries
            .clone();
        let unsafe_preflight_upload_error =
            materialize_restore_artifact_cleanup_evidence(&unsafe_preflight_upload)
                .expect_err("unsafe preflight upload path should fail");
        assert_eq!(
            unsafe_preflight_upload_error,
            "restore artifact preflight upload_file_entries must be safe uploads paths"
        );

        let mut duplicate_preflight_upload = base_request.clone();
        duplicate_preflight_upload
            .preflight
            .upload_file_entries
            .push("uploads/user/new-image.png".to_string());
        duplicate_preflight_upload
            .rollback_discoverability
            .archive_upload_file_entries = duplicate_preflight_upload
            .preflight
            .upload_file_entries
            .clone();
        let duplicate_preflight_upload_error =
            materialize_restore_artifact_cleanup_evidence(&duplicate_preflight_upload)
                .expect_err("duplicate preflight upload path should fail");
        assert_eq!(
            duplicate_preflight_upload_error,
            "restore artifact preflight upload_file_entries must not contain duplicates"
        );

        let mut unsafe_existing_upload = base_request.clone();
        unsafe_existing_upload
            .rollback_discoverability
            .existing_upload_file_entries = vec!["uploads/../outside.txt".to_string()];
        let unsafe_existing_upload_error =
            materialize_restore_artifact_cleanup_evidence(&unsafe_existing_upload)
                .expect_err("unsafe existing rollback upload path should fail");
        assert_eq!(
            unsafe_existing_upload_error,
            "restore artifact rollback existing_upload_file_entries must be safe uploads paths"
        );

        let mut duplicate_existing_upload = base_request.clone();
        duplicate_existing_upload
            .rollback_discoverability
            .existing_upload_file_entries
            .push("uploads/old.txt".to_string());
        let duplicate_existing_upload_error =
            materialize_restore_artifact_cleanup_evidence(&duplicate_existing_upload)
                .expect_err("duplicate existing rollback upload path should fail");
        assert_eq!(
            duplicate_existing_upload_error,
            "restore artifact rollback existing_upload_file_entries must not contain duplicates"
        );

        let mut upload_mismatch = base_request;
        upload_mismatch
            .rollback_discoverability
            .archive_upload_file_entries
            .push("uploads/user/extra.png".to_string());
        let upload_mismatch_error = materialize_restore_artifact_cleanup_evidence(&upload_mismatch)
            .expect_err("rollback/preflight upload mismatch should fail");
        assert_eq!(
            upload_mismatch_error,
            "restore artifact rollback archive uploads must match preflight uploads"
        );

        let mut replacement_mismatch = upload_mismatch;
        replacement_mismatch
            .rollback_discoverability
            .archive_upload_file_entries
            .pop();
        replacement_mismatch
            .rollback_discoverability
            .upload_stage_would_replace_existing = false;
        let replacement_mismatch_error =
            materialize_restore_artifact_cleanup_evidence(&replacement_mismatch)
                .expect_err("rollback/preflight replacement-readiness drift should fail");
        assert_eq!(
            replacement_mismatch_error,
            "restore artifact rollback replacement readiness must match preflight"
        );

        let mut missing_post_stage_visibility = replacement_mismatch.clone();
        missing_post_stage_visibility
            .rollback_discoverability
            .upload_stage_would_replace_existing = true;
        missing_post_stage_visibility.post_stage_visibility = None;
        let missing_post_stage_error =
            materialize_restore_artifact_cleanup_evidence(&missing_post_stage_visibility)
                .expect_err("upload restore evidence must bind post-stage visibility");
        assert_eq!(
            missing_post_stage_error,
            "restore artifact post-stage visibility evidence is required for upload entries"
        );

        let mut drifted_post_stage_visibility = missing_post_stage_visibility.clone();
        drifted_post_stage_visibility.post_stage_visibility =
            Some(RestoreUploadPostStageVisibilityPlan {
                staged_upload_file_entries: vec!["uploads/user/new-image.png".to_string()],
                visible_upload_file_entries: vec![],
                missing_visible_staged_upload_entries: vec![
                    "uploads/user/new-image.png".to_string(),
                ],
                unexpected_visible_upload_entries: vec![],
                stage_result_visibility_ready: false,
                replaced_existing_uploads: true,
                stop_line: super::RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE.to_string(),
            });
        let drifted_post_stage_error =
            materialize_restore_artifact_cleanup_evidence(&drifted_post_stage_visibility)
                .expect_err("drifted post-stage visibility must fail closed");
        assert_eq!(
            drifted_post_stage_error,
            "restore artifact post-stage visibility must be ready"
        );
    }

    #[cfg(unix)]
    #[test]
    fn restore_rollback_plan_ignores_existing_upload_symlinks() {
        let path = temp_archive_path("rollback-discoverability-symlink.tar.gz");
        write_archive(
            &path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/new-image.png", b"new-image".to_vec()),
            ],
        );
        let root = path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        let outside_dir = root.join("outside-target");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::create_dir_all(&outside_dir).expect("outside target should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        fs::write(outside_dir.join("outside.txt"), b"outside")
            .expect("outside target should write");
        std::os::unix::fs::symlink(&outside_dir, uploads_dir.join("linked-dir"))
            .expect("dir symlink should create");
        std::os::unix::fs::symlink(
            outside_dir.join("outside.txt"),
            uploads_dir.join("linked-file.txt"),
        )
        .expect("file symlink should create");

        let plan = plan_restore_upload_rollback_discoverability(&path, &uploads_dir)
            .expect("rollback discoverability should ignore symlinks");

        assert_eq!(
            plan.existing_upload_file_entries,
            vec!["uploads/old.txt".to_string()]
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("existing upload should survive"),
            b"old"
        );
        assert_eq!(
            fs::read(outside_dir.join("outside.txt")).expect("outside target should survive"),
            b"outside"
        );
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn restore_rollback_plan_rejects_unsafe_archive_before_scan() {
        let path = temp_archive_path("rollback-discoverability-unsafe.tar.gz");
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

        let err = plan_restore_upload_rollback_discoverability(&path, &uploads_dir)
            .expect_err("unsafe archive should fail");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads\\..\\outside.txt".to_string())
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("existing upload should survive"),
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
    fn restore_post_stage_visibility_matches_visible_staged_uploads() {
        let archive_path = temp_archive_path("stage-visibility-ok.tar.gz");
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
        let stage_result =
            stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
                .expect("uploads should stage");

        let visibility = plan_restore_upload_post_stage_visibility(&stage_result, &uploads_dir)
            .expect("post-stage visibility should plan");

        assert_eq!(
            visibility.staged_upload_file_entries,
            vec![
                "uploads/user/image.png".to_string(),
                "uploads/user/nested/file.txt".to_string(),
            ]
        );
        assert_eq!(
            visibility.visible_upload_file_entries,
            visibility.staged_upload_file_entries
        );
        assert!(visibility.stage_result_visibility_ready);
        assert!(visibility.missing_visible_staged_upload_entries.is_empty());
        assert!(visibility.unexpected_visible_upload_entries.is_empty());
        assert!(visibility.replaced_existing_uploads);
        assert_eq!(
            visibility.stop_line,
            RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE
        );
        assert!(
            visibility
                .stop_line
                .contains("local stage-result consistency proof only")
        );
        assert!(
            visibility
                .stop_line
                .contains("does not prove restore/import execution")
        );
        assert!(visibility.stop_line.contains("storage/artifact handoff"));
        assert!(visibility.stop_line.contains("broad /api cutover"));
        assert!(visibility.stop_line.contains("Python retirement"));
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn restore_post_stage_visibility_reports_drift_without_claiming_ready() {
        let archive_path = temp_archive_path("stage-visibility-drift.tar.gz");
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
        let stage_result = RestoreUploadStageResult {
            staged_files: vec![
                "uploads/user/image.png".to_string(),
                "uploads/user/nested/file.txt".to_string(),
            ],
            replaced_existing_uploads: false,
        };
        fs::create_dir_all(uploads_dir.join("user")).expect("uploads dir should exist");
        fs::write(uploads_dir.join("user/image.png"), b"new-image")
            .expect("visible staged upload should write");
        fs::write(uploads_dir.join("unexpected.txt"), b"old")
            .expect("unexpected upload should write");

        let visibility = plan_restore_upload_post_stage_visibility(&stage_result, &uploads_dir)
            .expect("drift should still be reportable");

        assert!(!visibility.stage_result_visibility_ready);
        assert_eq!(
            visibility.missing_visible_staged_upload_entries,
            vec!["uploads/user/nested/file.txt".to_string()]
        );
        assert_eq!(
            visibility.unexpected_visible_upload_entries,
            vec!["uploads/unexpected.txt".to_string()]
        );
        assert!(!visibility.replaced_existing_uploads);
        assert_eq!(
            visibility.stop_line,
            RESTORE_UPLOAD_POST_STAGE_VISIBILITY_STOP_LINE
        );
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn restore_post_stage_visibility_rejects_unsafe_stage_result_entries() {
        let archive_path = temp_archive_path("stage-visibility-unsafe.tar.gz");
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        let stage_result = RestoreUploadStageResult {
            staged_files: vec!["uploads/user/../escape.png".to_string()],
            replaced_existing_uploads: false,
        };

        let err = plan_restore_upload_post_stage_visibility(&stage_result, &uploads_dir)
            .expect_err("unsafe stage result should fail closed");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::UnsafeUploadPath(
                "uploads/user/../escape.png".to_string()
            )
        );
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
    fn stage_restore_upload_files_rejects_missing_data_before_touching_stage_dirs() {
        let archive_path = temp_archive_path("stage-missing-data.tar.gz");
        write_archive(
            &archive_path,
            &[("uploads/user/image.png", b"new-image".to_vec())],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");
        fs::create_dir_all(&stage_dir).expect("stage dir should exist");
        fs::write(stage_dir.join("sentinel.txt"), b"stage").expect("stage sentinel should write");
        fs::create_dir_all(&backup_dir).expect("backup dir should exist");
        fs::write(backup_dir.join("sentinel.txt"), b"backup")
            .expect("backup sentinel should write");

        let err = stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
            .expect_err("missing data.json should fail before stage dirs are touched");

        assert_eq!(err, RestoreArchiveInspectionError::MissingDataJson);
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert_eq!(
            fs::read(stage_dir.join("sentinel.txt")).expect("stage sentinel should survive"),
            b"stage"
        );
        assert_eq!(
            fs::read(backup_dir.join("sentinel.txt")).expect("backup sentinel should survive"),
            b"backup"
        );
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn stage_restore_upload_files_rejects_scratch_path_alias_before_mutating_uploads() {
        let archive_path = temp_archive_path("stage-alias.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let backup_dir = root.join(".restore-backup-test");

        let err =
            stage_restore_upload_files(&archive_path, &uploads_dir, &uploads_dir, &backup_dir)
                .expect_err("scratch path alias should fail before upload mutation");

        assert_eq!(err, RestoreArchiveInspectionError::StagePathAlias);
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert!(!backup_dir.exists());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    #[cfg(unix)]
    fn stage_restore_upload_files_rejects_scratch_symlink_before_mutating_uploads() {
        let archive_path = temp_archive_path("stage-symlink.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");
        let outside_stage = std::env::temp_dir().join(format!(
            "blackbox-restore-stage-symlink-target-{}",
            Uuid::new_v4()
        ));
        let outside_backup = std::env::temp_dir().join(format!(
            "blackbox-restore-backup-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&outside_stage).expect("outside stage target should exist");
        fs::create_dir_all(&outside_backup).expect("outside backup target should exist");

        std::os::unix::fs::symlink(&outside_stage, &stage_dir)
            .expect("stage symlink should be created");
        let stage_err =
            stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
                .expect_err("stage symlink should fail before upload mutation");

        assert_eq!(stage_err, RestoreArchiveInspectionError::StagePathAlias);
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert!(
            fs::symlink_metadata(&stage_dir)
                .expect("stage symlink should remain")
                .file_type()
                .is_symlink(),
            "stage scratch symlink must not be removed or followed"
        );
        assert!(outside_stage.exists());

        fs::remove_file(&stage_dir).expect("stage symlink should be removable");
        std::os::unix::fs::symlink(&outside_backup, &backup_dir)
            .expect("backup symlink should be created");
        let backup_err =
            stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
                .expect_err("backup symlink should fail before upload mutation");

        assert_eq!(backup_err, RestoreArchiveInspectionError::StagePathAlias);
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should still survive"),
            b"old"
        );
        assert!(
            fs::symlink_metadata(&backup_dir)
                .expect("backup symlink should remain")
                .file_type()
                .is_symlink(),
            "backup scratch symlink must not be removed or followed"
        );
        assert!(outside_backup.exists());

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_stage);
        let _ = fs::remove_dir_all(outside_backup);
    }

    #[test]
    #[cfg(unix)]
    fn stage_restore_upload_files_rejects_scratch_parent_symlink_before_mutating_uploads() {
        let archive_path = temp_archive_path("stage-parent-symlink.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let stage_parent = root.join("stage-parent-symlink");
        std::os::unix::fs::symlink(&uploads_dir, &stage_parent)
            .expect("stage parent symlink should be created");
        let stage_dir = stage_parent.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let err = stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
            .expect_err("stage parent symlink should fail before upload mutation");

        assert_eq!(err, RestoreArchiveInspectionError::StagePathAlias);
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert!(
            fs::symlink_metadata(&stage_parent)
                .expect("stage parent symlink should remain")
                .file_type()
                .is_symlink(),
            "stage scratch parent symlink must not be followed or removed"
        );
        assert!(
            !uploads_dir.join(".restore-stage-test").exists(),
            "staging through a symlinked parent must not create visible upload scratch files"
        );
        assert!(!backup_dir.exists());

        let _ = fs::remove_dir_all(root);
    }

    #[test]
    #[cfg(unix)]
    fn stage_restore_upload_files_rejects_scratch_ancestor_symlink_before_mutating_uploads() {
        let archive_path = temp_archive_path("stage-ancestor-symlink.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let stage_ancestor = root.join("stage-ancestor-symlink");
        std::os::unix::fs::symlink(&uploads_dir, &stage_ancestor)
            .expect("stage ancestor symlink should be created");
        let stage_dir = stage_ancestor.join("nested").join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let err = stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
            .expect_err("stage ancestor symlink should fail before upload mutation");

        assert_eq!(err, RestoreArchiveInspectionError::StagePathAlias);
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert!(
            fs::symlink_metadata(&stage_ancestor)
                .expect("stage ancestor symlink should remain")
                .file_type()
                .is_symlink(),
            "stage scratch ancestor symlink must not be followed or removed"
        );
        assert!(
            !uploads_dir.join("nested/.restore-stage-test").exists(),
            "staging through a symlinked ancestor must not create visible upload scratch files"
        );
        assert!(!backup_dir.exists());

        let _ = fs::remove_dir_all(root);
    }

    #[test]
    #[cfg(unix)]
    fn stage_restore_upload_files_rejects_uploads_root_symlink_before_mutating_uploads() {
        let archive_path = temp_archive_path("stage-uploads-symlink.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let outside_uploads = std::env::temp_dir().join(format!(
            "blackbox-restore-uploads-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&outside_uploads).expect("outside uploads target should exist");
        fs::write(outside_uploads.join("old.txt"), b"outside-old")
            .expect("outside upload should be written");
        let uploads_dir = root.join("uploads");
        std::os::unix::fs::symlink(&outside_uploads, &uploads_dir)
            .expect("uploads symlink should be created");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let err = stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
            .expect_err("uploads root symlink should fail before upload mutation");

        assert_eq!(err, RestoreArchiveInspectionError::StagePathAlias);
        assert!(
            fs::symlink_metadata(&uploads_dir)
                .expect("uploads symlink should remain")
                .file_type()
                .is_symlink(),
            "restore staging must not rename or follow a symlinked uploads root"
        );
        assert_eq!(
            fs::read(outside_uploads.join("old.txt")).expect("outside old upload should survive"),
            b"outside-old"
        );
        assert!(!stage_dir.exists());
        assert!(!backup_dir.exists());

        let _ = fs::remove_dir_all(root);
        let _ = fs::remove_dir_all(outside_uploads);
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
            RestoreArchiveInspectionError::UnsafeUploadPath("uploads\\..\\outside.txt".to_string())
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert!(!stage_dir.exists());
        assert!(!backup_dir.exists());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn stage_restore_upload_files_rejects_duplicate_upload_before_touching_stage_dirs() {
        let archive_path = temp_archive_path("stage-duplicate-upload.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"first".to_vec()),
                ("uploads/user/image.png", b"second".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        fs::create_dir_all(&uploads_dir).expect("uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old").expect("old upload should write");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let err = stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
            .expect_err("duplicate upload should fail before staging starts");

        assert_eq!(
            err,
            RestoreArchiveInspectionError::DuplicateUploadPath(
                "uploads/user/image.png".to_string()
            )
        );
        assert_eq!(
            fs::read(uploads_dir.join("old.txt")).expect("old upload should survive"),
            b"old"
        );
        assert!(!uploads_dir.join("user/image.png").exists());
        assert!(!stage_dir.exists());
        assert!(!backup_dir.exists());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    #[cfg(unix)]
    fn stage_restore_upload_files_keeps_uploads_visible_when_backup_cleanup_fails() {
        let archive_path = temp_archive_path("stage-backup-cleanup-fails.tar.gz");
        write_archive(
            &archive_path,
            &[
                ("data.json", b"{}".to_vec()),
                ("uploads/user/image.png", b"new-image".to_vec()),
            ],
        );
        let root = archive_path.parent().expect("parent dir");
        let uploads_dir = root.join("uploads");
        let locked_dir = uploads_dir.join("locked");
        fs::create_dir_all(&locked_dir).expect("locked old uploads dir should exist");
        fs::write(uploads_dir.join("old.txt"), b"old upload").expect("old upload should write");
        fs::write(locked_dir.join("old-nested.txt"), b"nested old upload")
            .expect("old nested upload should write");
        fs::set_permissions(&locked_dir, fs::Permissions::from_mode(0o000))
            .expect("locked dir permissions should be restricted");
        let stage_dir = root.join(".restore-stage-test");
        let backup_dir = root.join(".restore-backup-test");

        let result =
            stage_restore_upload_files(&archive_path, &uploads_dir, &stage_dir, &backup_dir)
                .expect("backup cleanup failure should not break the upload stage commit");

        assert_eq!(result.staged_files, vec!["uploads/user/image.png"]);
        assert!(result.replaced_existing_uploads);
        assert_eq!(
            fs::read(uploads_dir.join("user/image.png")).expect("new upload should exist"),
            b"new-image"
        );
        assert!(!stage_dir.exists());

        if backup_dir.exists() {
            fs::set_permissions(backup_dir.join("locked"), fs::Permissions::from_mode(0o700))
                .expect("backup nested dir permissions should be repairable");
        }
        let _ = fs::remove_dir_all(root);
    }
}
