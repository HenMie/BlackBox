use std::{
    fs,
    io::Write,
    path::{Component, Path, PathBuf},
};

use chrono::{Datelike, Utc};
use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaStoragePathMaterializeRequest {
    pub user_id: Uuid,
    pub filename: String,
    #[serde(default)]
    pub detected_mime_type: Option<String>,
    #[serde(default)]
    pub allowed_mime_prefixes: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaStoragePathResponseContract {
    pub storage_path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaFileWriteRequest {
    pub storage_path: String,
    pub content_bytes: Vec<u8>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaFileWriteResponseContract {
    pub storage_path: String,
    pub bytes_written: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaFileDeleteRequest {
    pub storage_path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaFileDeleteResponseContract {
    pub storage_path: String,
    pub deleted: bool,
}

pub const MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE: &str = concat!(
    "Media delete visibility preview validates path confinement and no-follow ",
    "visibility without deleting files."
);

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaFileDeleteVisibilityPreviewContract {
    pub storage_path: String,
    pub exists: bool,
    pub is_file: bool,
    pub byte_size: Option<u64>,
    pub delete_would_remove_file: bool,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaFileVisibilityRequest {
    pub storage_path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaFileVisibilityResponseContract {
    pub storage_path: String,
    pub exists: bool,
    pub is_file: bool,
    pub byte_size: Option<u64>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MediaStoragePathValidationError {
    MissingUserId,
    DangerousExtension(String),
    DisallowedMimeType(String),
}

impl MediaStoragePathValidationError {
    pub fn message(&self) -> String {
        match self {
            Self::MissingUserId => "media storage user_id is required".to_string(),
            Self::DangerousExtension(ext) => format!("File type not allowed: {ext}"),
            Self::DisallowedMimeType(mime_type) => {
                format!("File type not allowed: {mime_type}")
            }
        }
    }
}

impl std::fmt::Display for MediaStoragePathValidationError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.message())
    }
}

impl std::error::Error for MediaStoragePathValidationError {}

#[derive(Debug)]
pub enum MediaFileError {
    InvalidStoragePath,
    RefusingToOverwriteExistingFile,
    Io(std::io::Error),
}

impl MediaFileError {
    pub fn message(&self) -> String {
        match self {
            Self::InvalidStoragePath => "Invalid storage path".to_string(),
            Self::RefusingToOverwriteExistingFile => {
                "Refusing to overwrite existing media file".to_string()
            }
            Self::Io(err) => format!("Media file operation failed: {err}"),
        }
    }
}

impl std::fmt::Display for MediaFileError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.message())
    }
}

impl std::error::Error for MediaFileError {}

impl From<std::io::Error> for MediaFileError {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value)
    }
}

const DANGEROUS_EXTENSIONS: &[&str] = &[
    ".exe", ".bat", ".cmd", ".com", ".scr", ".pif", ".msi", ".dll", ".sys",
];

fn basename_posix(filename: &str) -> &str {
    filename.rsplit('/').next().unwrap_or(filename)
}

pub fn sanitize_media_filename(filename: &str) -> String {
    let name = basename_posix(filename);
    let sanitized: String = name
        .chars()
        .map(|ch| {
            if ch.is_ascii_alphanumeric() || matches!(ch, '_' | '.' | '-') {
                ch
            } else {
                '_'
            }
        })
        .collect();
    if sanitized.is_empty() {
        "unnamed".to_string()
    } else {
        sanitized
    }
}

fn sanitized_extension(filename: &str) -> Option<String> {
    let sanitized = sanitize_media_filename(filename);
    let idx = sanitized.rfind('.')?;
    if idx == 0 || idx == sanitized.len() - 1 {
        return None;
    }
    Some(sanitized[idx..].to_ascii_lowercase())
}

pub fn media_filename_dangerous_extension(filename: &str) -> Option<String> {
    sanitized_extension(filename)
        .filter(|extension| DANGEROUS_EXTENSIONS.contains(&extension.as_str()))
}

pub fn media_mime_type_allowed(mime_type: &str, allowed_mime_prefixes: &[String]) -> bool {
    allowed_mime_prefixes.iter().any(|prefix| {
        let prefix = prefix.trim();
        !prefix.is_empty() && mime_type.starts_with(prefix)
    })
}

pub fn validate_media_storage_metadata(
    request: &MediaStoragePathMaterializeRequest,
) -> Result<(), MediaStoragePathValidationError> {
    if let Some(extension) = media_filename_dangerous_extension(&request.filename) {
        return Err(MediaStoragePathValidationError::DangerousExtension(
            extension,
        ));
    }

    if let Some(mime_type) = request.detected_mime_type.as_deref()
        && !media_mime_type_allowed(mime_type, &request.allowed_mime_prefixes)
    {
        return Err(MediaStoragePathValidationError::DisallowedMimeType(
            mime_type.to_string(),
        ));
    }

    Ok(())
}

pub fn materialize_media_storage_path_with_parts(
    user_id: Uuid,
    filename: &str,
    uuid_prefix: &str,
    year: i32,
    month: u32,
) -> MediaStoragePathResponseContract {
    let safe_name = sanitize_media_filename(filename);
    MediaStoragePathResponseContract {
        storage_path: format!("uploads/{user_id}/{year}/{month:02}/{uuid_prefix}_{safe_name}"),
    }
}

pub fn materialize_media_storage_path(
    request: &MediaStoragePathMaterializeRequest,
) -> Result<MediaStoragePathResponseContract, MediaStoragePathValidationError> {
    if request.user_id.is_nil() {
        return Err(MediaStoragePathValidationError::MissingUserId);
    }
    validate_media_storage_metadata(request)?;
    let now = Utc::now();
    let uuid_prefix = Uuid::new_v4().simple().to_string()[..8].to_string();
    Ok(materialize_media_storage_path_with_parts(
        request.user_id,
        &request.filename,
        &uuid_prefix,
        now.year(),
        now.month(),
    ))
}

pub fn media_relative_storage_path_is_safe(relative_path: &str) -> bool {
    !relative_path_has_unsafe_component(relative_path)
}

fn relative_path_has_unsafe_component(relative_path: &str) -> bool {
    let path = Path::new(relative_path);
    relative_path.is_empty()
        || path.is_absolute()
        || path.components().any(|component| {
            matches!(
                component,
                Component::ParentDir | Component::RootDir | Component::Prefix(_)
            )
        })
}

fn canonical_storage_root(storage_root: &Path) -> Result<PathBuf, MediaFileError> {
    match fs::symlink_metadata(storage_root) {
        Ok(metadata) => {
            let file_type = metadata.file_type();
            if file_type.is_symlink() || !file_type.is_dir() {
                return Err(MediaFileError::InvalidStoragePath);
            }
        }
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
            ensure_storage_root_exists_no_follow(storage_root)?;
        }
        Err(err) => return Err(MediaFileError::Io(err)),
    }
    Ok(storage_root.canonicalize()?)
}

fn ensure_storage_root_exists_no_follow(storage_root: &Path) -> Result<(), MediaFileError> {
    if storage_root.as_os_str().is_empty()
        || storage_root
            .components()
            .any(|component| matches!(component, Component::ParentDir))
    {
        return Err(MediaFileError::InvalidStoragePath);
    }

    let mut current = storage_root.to_path_buf();
    let mut missing_descendants = Vec::new();
    loop {
        match fs::symlink_metadata(&current) {
            Ok(metadata) => {
                ensure_directory_file_type_no_follow(metadata.file_type())?;
                break;
            }
            Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
                let Some(name) = current.file_name() else {
                    current.push(".");
                    let metadata = fs::symlink_metadata(&current).map_err(MediaFileError::Io)?;
                    ensure_directory_file_type_no_follow(metadata.file_type())?;
                    break;
                };
                missing_descendants.push(name.to_os_string());
                if !current.pop() {
                    return Err(MediaFileError::Io(err));
                }
            }
            Err(err) => return Err(MediaFileError::Io(err)),
        }
    }

    while let Some(descendant) = missing_descendants.pop() {
        current.push(descendant);
        match fs::create_dir(&current) {
            Ok(()) => {}
            Err(err) if err.kind() == std::io::ErrorKind::AlreadyExists => {}
            Err(err) => return Err(MediaFileError::Io(err)),
        }
        let metadata = fs::symlink_metadata(&current).map_err(MediaFileError::Io)?;
        ensure_directory_file_type_no_follow(metadata.file_type())?;
    }

    Ok(())
}

fn ensure_directory_file_type_no_follow(file_type: fs::FileType) -> Result<(), MediaFileError> {
    if file_type.is_symlink() || !file_type.is_dir() {
        return Err(MediaFileError::InvalidStoragePath);
    }
    Ok(())
}

fn existing_canonical_storage_root_no_follow(
    storage_root: &Path,
) -> Result<Option<PathBuf>, MediaFileError> {
    let metadata = match fs::symlink_metadata(storage_root) {
        Ok(metadata) => metadata,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(err) => return Err(MediaFileError::Io(err)),
    };
    let file_type = metadata.file_type();
    if file_type.is_symlink() || !file_type.is_dir() {
        return Err(MediaFileError::InvalidStoragePath);
    }
    Ok(Some(storage_root.canonicalize()?))
}

fn ensure_directory_no_follow(path: &Path) -> Result<(), MediaFileError> {
    match fs::symlink_metadata(path) {
        Ok(metadata) => {
            let file_type = metadata.file_type();
            if file_type.is_symlink() || !file_type.is_dir() {
                return Err(MediaFileError::InvalidStoragePath);
            }
            Ok(())
        }
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
            match fs::create_dir(path) {
                Ok(()) => {}
                Err(create_err) if create_err.kind() == std::io::ErrorKind::AlreadyExists => {}
                Err(create_err) => return Err(MediaFileError::Io(create_err)),
            }
            ensure_directory_no_follow(path)
        }
        Err(err) => Err(MediaFileError::Io(err)),
    }
}

fn ensure_parent_within_root(
    canonical_root: &Path,
    relative_path: &str,
) -> Result<PathBuf, MediaFileError> {
    let relative = Path::new(relative_path);
    let mut current = canonical_root.to_path_buf();
    let mut components = relative.components().peekable();
    while let Some(component) = components.next() {
        let Component::Normal(part) = component else {
            return Err(MediaFileError::InvalidStoragePath);
        };
        if components.peek().is_none() {
            break;
        }
        current.push(part);
        ensure_directory_no_follow(&current)?;
    }

    Ok(current)
}

fn resolve_existing_media_parent_no_follow(
    canonical_root: &Path,
    relative_parent: &Path,
) -> Result<Option<PathBuf>, MediaFileError> {
    let mut current = canonical_root.to_path_buf();
    for component in relative_parent.components() {
        let Component::Normal(part) = component else {
            return Err(MediaFileError::InvalidStoragePath);
        };
        current.push(part);
        let metadata = match fs::symlink_metadata(&current) {
            Ok(metadata) => metadata,
            Err(err) if err.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(err) => return Err(MediaFileError::Io(err)),
        };
        let file_type = metadata.file_type();
        if file_type.is_symlink() {
            return Err(MediaFileError::InvalidStoragePath);
        }
        if !file_type.is_dir() {
            return Ok(None);
        }
    }
    Ok(Some(current))
}

fn create_temp_media_file_for_commit(parent: &Path) -> Result<(PathBuf, fs::File), MediaFileError> {
    for _ in 0..16 {
        let temp_path = parent.join(format!(
            ".blackbox-media-write-{}.tmp",
            Uuid::new_v4().simple()
        ));
        match fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&temp_path)
        {
            Ok(file) => return Ok((temp_path, file)),
            Err(err) if err.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(err) => return Err(MediaFileError::Io(err)),
        }
    }

    Err(MediaFileError::Io(std::io::Error::new(
        std::io::ErrorKind::AlreadyExists,
        "could not create unique media temp file",
    )))
}

fn remove_temp_media_file_best_effort(temp_path: &Path) {
    let _ = fs::remove_file(temp_path);
}

fn commit_temp_media_file_no_replace(
    temp_path: &Path,
    full_path: &Path,
) -> Result<(), MediaFileError> {
    match fs::hard_link(temp_path, full_path) {
        Ok(()) => {
            remove_temp_media_file_best_effort(temp_path);
            Ok(())
        }
        Err(err) if err.kind() == std::io::ErrorKind::AlreadyExists => {
            remove_temp_media_file_best_effort(temp_path);
            Err(MediaFileError::RefusingToOverwriteExistingFile)
        }
        Err(err) => {
            remove_temp_media_file_best_effort(temp_path);
            Err(MediaFileError::Io(err))
        }
    }
}

pub fn resolve_media_storage_path_for_write(
    storage_root: &Path,
    relative_path: &str,
) -> Result<PathBuf, MediaFileError> {
    if relative_path_has_unsafe_component(relative_path) {
        return Err(MediaFileError::InvalidStoragePath);
    }
    let canonical_root = canonical_storage_root(storage_root)?;
    let parent = ensure_parent_within_root(&canonical_root, relative_path)?;
    let filename = Path::new(relative_path)
        .file_name()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let full_path = parent.join(filename);
    match fs::symlink_metadata(&full_path) {
        Ok(metadata) => {
            if metadata.file_type().is_symlink() {
                return Err(MediaFileError::InvalidStoragePath);
            }
            let canonical_target = full_path
                .canonicalize()
                .map_err(|_| MediaFileError::InvalidStoragePath)?;
            if !canonical_target.starts_with(&canonical_root) {
                return Err(MediaFileError::InvalidStoragePath);
            }
        }
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {}
        Err(err) => return Err(MediaFileError::Io(err)),
    }
    Ok(full_path)
}

pub fn resolve_new_media_storage_path_for_write(
    storage_root: &Path,
    relative_path: &str,
) -> Result<PathBuf, MediaFileError> {
    let full_path = resolve_media_storage_path_for_write(storage_root, relative_path)?;
    match fs::symlink_metadata(&full_path) {
        Ok(_) => Err(MediaFileError::RefusingToOverwriteExistingFile),
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => Ok(full_path),
        Err(err) => Err(MediaFileError::Io(err)),
    }
}

pub fn write_media_file(
    storage_root: &Path,
    request: &MediaFileWriteRequest,
) -> Result<MediaFileWriteResponseContract, MediaFileError> {
    let full_path = resolve_new_media_storage_path_for_write(storage_root, &request.storage_path)?;
    let parent = full_path
        .parent()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let (temp_path, mut file) = create_temp_media_file_for_commit(parent)?;
    if let Err(err) = file.write_all(&request.content_bytes) {
        remove_temp_media_file_best_effort(&temp_path);
        return Err(MediaFileError::Io(err));
    }
    if let Err(err) = file.sync_all() {
        remove_temp_media_file_best_effort(&temp_path);
        return Err(MediaFileError::Io(err));
    }
    drop(file);
    commit_temp_media_file_no_replace(&temp_path, &full_path)?;
    Ok(MediaFileWriteResponseContract {
        storage_path: request.storage_path.clone(),
        bytes_written: request.content_bytes.len(),
    })
}

pub fn delete_media_file(
    storage_root: &Path,
    request: &MediaFileDeleteRequest,
) -> Result<MediaFileDeleteResponseContract, MediaFileError> {
    let Some((full_path, metadata)) =
        resolve_media_delete_candidate_no_follow(storage_root, &request.storage_path)?
    else {
        return Ok(MediaFileDeleteResponseContract {
            storage_path: request.storage_path.clone(),
            deleted: false,
        });
    };
    if !metadata.file_type().is_file() {
        return Ok(MediaFileDeleteResponseContract {
            storage_path: request.storage_path.clone(),
            deleted: false,
        });
    }
    fs::remove_file(full_path)?;
    Ok(MediaFileDeleteResponseContract {
        storage_path: request.storage_path.clone(),
        deleted: true,
    })
}

fn resolve_media_delete_candidate_no_follow(
    storage_root: &Path,
    relative_path: &str,
) -> Result<Option<(PathBuf, fs::Metadata)>, MediaFileError> {
    if relative_path_has_unsafe_component(relative_path) {
        return Err(MediaFileError::InvalidStoragePath);
    }
    let Some(canonical_root) = existing_canonical_storage_root_no_follow(storage_root)? else {
        return Ok(None);
    };
    let relative_path = Path::new(relative_path);
    let parent = relative_path
        .parent()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let filename = relative_path
        .file_name()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let Some(parent_path) = resolve_existing_media_parent_no_follow(&canonical_root, parent)?
    else {
        return Ok(None);
    };
    let full_path = parent_path.join(filename);
    match fs::symlink_metadata(&full_path) {
        Ok(metadata) => Ok(Some((full_path, metadata))),
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(err) => Err(MediaFileError::Io(err)),
    }
}

pub fn preview_media_file_delete_visibility(
    storage_root: &Path,
    request: &MediaFileDeleteRequest,
) -> Result<MediaFileDeleteVisibilityPreviewContract, MediaFileError> {
    let Some((_, metadata)) =
        resolve_media_delete_candidate_no_follow(storage_root, &request.storage_path)?
    else {
        return Ok(MediaFileDeleteVisibilityPreviewContract {
            storage_path: request.storage_path.clone(),
            exists: false,
            is_file: false,
            byte_size: None,
            delete_would_remove_file: false,
            stop_line: MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE.to_string(),
        });
    };
    let is_file = metadata.file_type().is_file();
    Ok(MediaFileDeleteVisibilityPreviewContract {
        storage_path: request.storage_path.clone(),
        exists: true,
        is_file,
        byte_size: is_file.then_some(metadata.len()),
        delete_would_remove_file: is_file,
        stop_line: MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE.to_string(),
    })
}

pub fn resolve_existing_media_storage_path(
    storage_root: &Path,
    relative_path: &str,
) -> Result<Option<PathBuf>, MediaFileError> {
    if relative_path_has_unsafe_component(relative_path) {
        return Err(MediaFileError::InvalidStoragePath);
    }
    let Some(canonical_root) = existing_canonical_storage_root_no_follow(storage_root)? else {
        return Ok(None);
    };
    let relative_path = Path::new(relative_path);
    let parent = relative_path
        .parent()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let filename = relative_path
        .file_name()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let Some(parent_path) = resolve_existing_media_parent_no_follow(&canonical_root, parent)?
    else {
        return Ok(None);
    };
    let full_path = parent_path.join(filename);
    match fs::symlink_metadata(&full_path) {
        Ok(metadata) if metadata.file_type().is_symlink() => {
            Err(MediaFileError::InvalidStoragePath)
        }
        Ok(_) => {
            if !full_path.starts_with(&canonical_root) {
                return Err(MediaFileError::InvalidStoragePath);
            }
            Ok(Some(full_path))
        }
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(err) => Err(MediaFileError::Io(err)),
    }
}

fn media_file_visibility_metadata_no_follow(path: &Path) -> Result<fs::Metadata, MediaFileError> {
    let metadata = fs::symlink_metadata(path)?;
    if metadata.file_type().is_symlink() {
        return Err(MediaFileError::InvalidStoragePath);
    }
    Ok(metadata)
}

pub fn probe_media_file_visibility(
    storage_root: &Path,
    request: &MediaFileVisibilityRequest,
) -> Result<MediaFileVisibilityResponseContract, MediaFileError> {
    let Some(full_path) = resolve_existing_media_storage_path(storage_root, &request.storage_path)?
    else {
        return Ok(MediaFileVisibilityResponseContract {
            storage_path: request.storage_path.clone(),
            exists: false,
            is_file: false,
            byte_size: None,
        });
    };
    let metadata = media_file_visibility_metadata_no_follow(&full_path)?;
    let is_file = metadata.is_file();
    Ok(MediaFileVisibilityResponseContract {
        storage_path: request.storage_path.clone(),
        exists: true,
        is_file,
        byte_size: is_file.then_some(metadata.len()),
    })
}
