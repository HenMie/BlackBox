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
    "Media delete visibility preview is Rust local cleanup proof only: it mirrors ",
    "delete path confinement and no-follow visibility without deleting files, and ",
    "does not prove cleanup handoff, storage/artifact handoff, broad /api cutover, ",
    "Phase 5 completion, or Python retirement."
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

#[cfg(test)]
mod tests {
    use std::fs;
    use std::io::Write;

    use uuid::Uuid;

    use super::{
        MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE, MediaFileDeleteRequest,
        MediaFileVisibilityRequest, MediaFileWriteRequest, MediaStoragePathMaterializeRequest,
        MediaStoragePathValidationError, commit_temp_media_file_no_replace,
        create_temp_media_file_for_commit, delete_media_file, materialize_media_storage_path,
        materialize_media_storage_path_with_parts, media_file_visibility_metadata_no_follow,
        preview_media_file_delete_visibility, probe_media_file_visibility,
        resolve_media_storage_path_for_write, sanitize_media_filename,
        validate_media_storage_metadata, write_media_file,
    };

    #[test]
    fn sanitize_media_filename_matches_python_safe_filename_policy() {
        assert_eq!(sanitize_media_filename("photo.jpg"), "photo.jpg");
        assert_eq!(sanitize_media_filename("some/path/photo.jpg"), "photo.jpg");
        assert_eq!(
            sanitize_media_filename("my file (1).jpg"),
            "my_file__1_.jpg"
        );
        assert_eq!(sanitize_media_filename(""), "unnamed");
        assert_eq!(
            sanitize_media_filename("evil/../../../etc/passwd"),
            "passwd"
        );
    }

    #[test]
    fn materialize_media_storage_path_matches_python_relative_path_shape() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000123").expect("uuid should parse");
        let response = materialize_media_storage_path_with_parts(
            user_id,
            "my file (1).jpg",
            "abcd1234",
            2026,
            4,
        );

        assert_eq!(
            response.storage_path,
            "uploads/00000000-0000-0000-0000-000000000123/2026/04/abcd1234_my_file__1_.jpg"
        );
    }

    #[test]
    fn validate_media_storage_metadata_rejects_dangerous_extension() {
        let request = MediaStoragePathMaterializeRequest {
            user_id: Uuid::nil(),
            filename: "some/path/evil.EXE".to_string(),
            detected_mime_type: Some("image/png".to_string()),
            allowed_mime_prefixes: vec!["image/".to_string()],
        };

        assert_eq!(
            validate_media_storage_metadata(&request),
            Err(MediaStoragePathValidationError::DangerousExtension(
                ".exe".to_string()
            ))
        );
    }

    #[test]
    fn validate_media_storage_metadata_rejects_disallowed_mime_type() {
        let request = MediaStoragePathMaterializeRequest {
            user_id: Uuid::nil(),
            filename: "photo.png".to_string(),
            detected_mime_type: Some("application/x-shellscript".to_string()),
            allowed_mime_prefixes: vec!["image/".to_string()],
        };

        assert_eq!(
            validate_media_storage_metadata(&request),
            Err(MediaStoragePathValidationError::DisallowedMimeType(
                "application/x-shellscript".to_string()
            ))
        );
    }

    #[test]
    fn validate_media_storage_metadata_rejects_blank_allowed_mime_prefixes() {
        let request = MediaStoragePathMaterializeRequest {
            user_id: Uuid::nil(),
            filename: "photo.png".to_string(),
            detected_mime_type: Some("application/x-shellscript".to_string()),
            allowed_mime_prefixes: vec!["".to_string(), "   ".to_string()],
        };

        assert_eq!(
            validate_media_storage_metadata(&request),
            Err(MediaStoragePathValidationError::DisallowedMimeType(
                "application/x-shellscript".to_string()
            ))
        );
    }

    #[test]
    fn materialize_media_storage_path_validates_metadata_before_materializing() {
        let request = MediaStoragePathMaterializeRequest {
            user_id: Uuid::nil(),
            filename: "evil.exe".to_string(),
            detected_mime_type: Some("image/png".to_string()),
            allowed_mime_prefixes: vec!["image/".to_string()],
        };

        let error = materialize_media_storage_path(&request)
            .expect_err("dangerous extension should block materialization");
        assert_eq!(error.to_string(), "media storage user_id is required");
    }

    #[test]
    fn materialize_media_storage_path_rejects_nil_user_before_materializing() {
        let request = MediaStoragePathMaterializeRequest {
            user_id: Uuid::nil(),
            filename: "photo.png".to_string(),
            detected_mime_type: Some("image/png".to_string()),
            allowed_mime_prefixes: vec!["image/".to_string()],
        };

        let error = materialize_media_storage_path(&request)
            .expect_err("nil user should block storage path materialization");
        assert_eq!(error.to_string(), "media storage user_id is required");
    }

    #[test]
    fn materialize_media_storage_path_rejects_metadata_before_materializing() {
        let request = MediaStoragePathMaterializeRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123")
                .expect("uuid should parse"),
            filename: "evil.exe".to_string(),
            detected_mime_type: Some("image/png".to_string()),
            allowed_mime_prefixes: vec!["image/".to_string()],
        };

        let error = materialize_media_storage_path(&request)
            .expect_err("dangerous extension should block materialization");
        assert_eq!(error.to_string(), "File type not allowed: .exe");
    }

    #[test]
    fn write_media_file_enforces_storage_root_boundary() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-write-{}", Uuid::new_v4()));
        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };

        let response = write_media_file(&storage_root, &request).expect("write should succeed");

        assert_eq!(response.bytes_written, 5);
        assert_eq!(
            fs::read(storage_root.join("uploads/user/photo.txt")).expect("file should exist"),
            b"hello"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn write_media_file_refuses_to_overwrite_existing_regular_file() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-write-{}", Uuid::new_v4()));
        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"new".to_vec(),
        };
        let existing_path = storage_root.join(&request.storage_path);
        fs::create_dir_all(existing_path.parent().expect("parent should exist"))
            .expect("storage parent should be created");
        fs::write(&existing_path, b"old").expect("existing file should be written");

        let error =
            write_media_file(&storage_root, &request).expect_err("existing file should fail");

        assert_eq!(
            error.to_string(),
            "Refusing to overwrite existing media file"
        );
        assert_eq!(
            fs::read(&existing_path).expect("existing file should remain"),
            b"old"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn write_media_file_commits_from_hidden_temp_without_leftover_temp_artifact() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-write-temp-{}", Uuid::new_v4()));
        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };

        let response = write_media_file(&storage_root, &request).expect("write should succeed");

        assert_eq!(response.bytes_written, 5);
        let final_path = storage_root.join(&request.storage_path);
        assert_eq!(
            fs::read(&final_path).expect("final file should exist"),
            b"hello"
        );
        let temp_artifacts: Vec<_> =
            fs::read_dir(final_path.parent().expect("parent should exist"))
                .expect("parent should be readable")
                .filter_map(Result::ok)
                .filter(|entry| {
                    entry
                        .file_name()
                        .to_string_lossy()
                        .starts_with(".blackbox-media-write-")
                })
                .collect();
        assert!(
            temp_artifacts.is_empty(),
            "successful writes must not leave hidden temp artifacts beside the final media file"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn temp_media_file_commit_refuses_raced_final_path_without_overwrite() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-write-race-{}", Uuid::new_v4()));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        let final_path = parent.join("photo.txt");
        fs::write(&final_path, b"old").expect("existing final file should be written");
        let (temp_path, mut temp_file) =
            create_temp_media_file_for_commit(&parent).expect("temp media file should be created");
        temp_file
            .write_all(b"new")
            .expect("temp media content should be written");
        temp_file
            .sync_all()
            .expect("temp media content should be synced");
        drop(temp_file);

        let error = commit_temp_media_file_no_replace(&temp_path, &final_path)
            .expect_err("commit must not overwrite a raced final file");

        assert_eq!(
            error.to_string(),
            "Refusing to overwrite existing media file"
        );
        assert_eq!(
            fs::read(&final_path).expect("existing final file should survive"),
            b"old"
        );
        assert!(
            !temp_path.exists(),
            "failed no-replace commit must remove the hidden temp artifact"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn write_media_file_rejects_path_traversal() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-write-{}", Uuid::new_v4()));
        let request = MediaFileWriteRequest {
            storage_path: "../outside.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };

        let error = write_media_file(&storage_root, &request)
            .expect_err("path traversal should be rejected");

        assert_eq!(error.to_string(), "Invalid storage path");
        if storage_root.exists() {
            fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
        }
    }

    #[test]
    fn delete_media_file_is_idempotent_and_boundary_checked() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-delete-{}", Uuid::new_v4()));
        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };
        write_media_file(&storage_root, &request).expect("write should succeed");

        let delete = MediaFileDeleteRequest {
            storage_path: request.storage_path,
        };
        let first = delete_media_file(&storage_root, &delete).expect("delete should succeed");
        let second =
            delete_media_file(&storage_root, &delete).expect("delete should be idempotent");

        assert!(first.deleted);
        assert!(!second.deleted);
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn delete_media_file_skips_non_file_targets() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-delete-dir-{}", Uuid::new_v4()));
        let target_dir = storage_root.join("uploads/user/photo.txt");
        fs::create_dir_all(&target_dir).expect("directory target should exist");

        let response = delete_media_file(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect("directory target should be skipped instead of failing");

        assert!(!response.deleted);
        assert!(target_dir.is_dir());
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn delete_media_file_skips_final_symlink_without_removing_target() {
        use std::os::unix::fs::symlink;

        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-delete-symlink-{}", Uuid::new_v4()));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        let target = parent.join("target.txt");
        fs::write(&target, b"must-survive").expect("target file should be written");
        let symlink_path = parent.join("photo.txt");
        symlink(&target, &symlink_path).expect("same-root final symlink should be created");

        let response = delete_media_file(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect("final symlink should be skipped instead of followed");

        assert!(!response.deleted);
        assert!(
            fs::symlink_metadata(&symlink_path)
                .expect("symlink should remain")
                .file_type()
                .is_symlink(),
            "delete must not remove or follow a final symlink"
        );
        assert_eq!(
            fs::read(&target).expect("target should remain visible"),
            b"must-survive"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn delete_media_file_rejects_intermediate_parent_symlink() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-delete-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let user_dir = storage_root.join("uploads/user");
        let redirect_dir = storage_root.join("uploads/redirect");
        fs::create_dir_all(&user_dir).expect("user dir should be created");
        fs::create_dir_all(redirect_dir.join("04")).expect("redirect month dir should be created");
        let redirected_file = redirect_dir.join("04/photo.txt");
        fs::write(&redirected_file, b"must-survive").expect("redirected file should be written");
        let parent_symlink = user_dir.join("2026");
        symlink(&redirect_dir, &parent_symlink).expect("parent symlink should be created");

        let error = delete_media_file(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: "uploads/user/2026/04/photo.txt".to_string(),
            },
        )
        .expect_err("intermediate parent symlink should be rejected");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&parent_symlink)
                .expect("parent symlink should remain")
                .file_type()
                .is_symlink(),
            "delete must not replace or follow a parent symlink"
        );
        assert_eq!(
            fs::read(&redirected_file).expect("redirected file should remain"),
            b"must-survive"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn preview_media_file_delete_visibility_reports_regular_file_without_deleting() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-delete-preview-{}", Uuid::new_v4()));
        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };
        write_media_file(&storage_root, &request).expect("write should succeed");

        let response = preview_media_file_delete_visibility(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: request.storage_path.clone(),
            },
        )
        .expect("delete preview should succeed");

        assert_eq!(response.storage_path, request.storage_path);
        assert!(response.exists);
        assert!(response.is_file);
        assert_eq!(response.byte_size, Some(5));
        assert!(response.delete_would_remove_file);
        assert_eq!(
            response.stop_line,
            MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE
        );
        assert!(response.stop_line.contains("without deleting files"));
        assert!(response.stop_line.contains("cleanup handoff"));
        assert!(response.stop_line.contains("storage/artifact handoff"));
        assert!(response.stop_line.contains("broad /api cutover"));
        assert!(response.stop_line.contains("Phase 5 completion"));
        assert!(response.stop_line.contains("Python retirement"));
        assert_eq!(
            fs::read(storage_root.join("uploads/user/photo.txt"))
                .expect("preview must preserve file"),
            b"hello"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn preview_media_file_delete_visibility_is_missing_when_storage_root_or_parent_is_absent() {
        let missing_root =
            std::env::temp_dir().join(format!("blackbox-media-delete-preview-{}", Uuid::new_v4()));

        let missing_root_response = preview_media_file_delete_visibility(
            &missing_root,
            &MediaFileDeleteRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect("missing storage root should be a non-existing delete preview");

        assert!(!missing_root_response.exists);
        assert!(!missing_root_response.is_file);
        assert_eq!(missing_root_response.byte_size, None);
        assert!(!missing_root_response.delete_would_remove_file);
        assert_eq!(
            missing_root_response.stop_line,
            MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE
        );

        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-delete-preview-{}", Uuid::new_v4()));
        fs::create_dir_all(storage_root.join("uploads"))
            .expect("partial storage root should be created");

        let missing_parent_response = preview_media_file_delete_visibility(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect("missing parent should be a non-existing delete preview");

        assert!(!missing_parent_response.exists);
        assert!(!missing_parent_response.is_file);
        assert_eq!(missing_parent_response.byte_size, None);
        assert!(!missing_parent_response.delete_would_remove_file);
        assert_eq!(
            missing_parent_response.stop_line,
            MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn preview_media_file_delete_visibility_skips_directory_targets() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-delete-preview-dir-{}",
            Uuid::new_v4()
        ));
        let target_dir = storage_root.join("uploads/user/photo.txt");
        fs::create_dir_all(&target_dir).expect("directory target should exist");

        let response = preview_media_file_delete_visibility(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect("directory target should be skipped instead of failing");

        assert!(response.exists);
        assert!(!response.is_file);
        assert_eq!(response.byte_size, None);
        assert!(!response.delete_would_remove_file);
        assert_eq!(
            response.stop_line,
            MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE
        );
        assert!(target_dir.is_dir());
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn preview_media_file_delete_visibility_rejects_path_traversal() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-delete-preview-{}", Uuid::new_v4()));

        let error = preview_media_file_delete_visibility(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: "../outside.txt".to_string(),
            },
        )
        .expect_err("path traversal should be rejected");

        assert_eq!(error.to_string(), "Invalid storage path");
    }

    #[cfg(unix)]
    #[test]
    fn preview_media_file_delete_visibility_skips_final_symlink_without_following_target() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-delete-preview-symlink-{}",
            Uuid::new_v4()
        ));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        let target = parent.join("target.txt");
        fs::write(&target, b"must-survive").expect("target file should be written");
        let symlink_path = parent.join("photo.txt");
        symlink(&target, &symlink_path).expect("same-root final symlink should be created");

        let response = preview_media_file_delete_visibility(
            &storage_root,
            &MediaFileDeleteRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect("final symlink should be skipped instead of followed");

        assert!(response.exists);
        assert!(!response.is_file);
        assert_eq!(response.byte_size, None);
        assert!(!response.delete_would_remove_file);
        assert_eq!(
            response.stop_line,
            MEDIA_FILE_DELETE_VISIBILITY_PREVIEW_STOP_LINE
        );
        assert!(
            fs::symlink_metadata(&symlink_path)
                .expect("symlink should remain")
                .file_type()
                .is_symlink(),
            "preview must not remove or follow a final symlink"
        );
        assert_eq!(
            fs::read(&target).expect("target should remain visible"),
            b"must-survive"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn resolve_media_storage_path_for_write_rejects_absolute_path() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-write-{}", Uuid::new_v4()));

        let error = resolve_media_storage_path_for_write(&storage_root, "/tmp/outside.txt")
            .expect_err("absolute path should be rejected");

        assert_eq!(error.to_string(), "Invalid storage path");
        if storage_root.exists() {
            fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
        }
    }

    #[cfg(unix)]
    #[test]
    fn resolve_media_storage_path_for_write_rejects_final_symlink_leaf() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-write-final-symlink-{}",
            Uuid::new_v4()
        ));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        let target = parent.join("target.txt");
        fs::write(&target, b"must-not-write-through").expect("target file should be written");
        let symlink_path = parent.join("photo.txt");
        symlink(&target, &symlink_path).expect("same-root final symlink should be created");

        let error = resolve_media_storage_path_for_write(&storage_root, "uploads/user/photo.txt")
            .expect_err("final symlink should be rejected instead of accepted for writing");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&symlink_path)
                .expect("symlink should remain")
                .file_type()
                .is_symlink(),
            "write resolution must not remove a final symlink"
        );
        assert_eq!(
            fs::read(&target).expect("target should remain visible"),
            b"must-not-write-through"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn write_media_file_rejects_existing_symlink_escape() {
        use std::os::unix::fs::symlink;

        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-write-{}", Uuid::new_v4()));
        let outside_dir =
            std::env::temp_dir().join(format!("blackbox-media-outside-{}", Uuid::new_v4()));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        fs::create_dir_all(&outside_dir).expect("outside dir should be created");
        let outside_file = outside_dir.join("outside.txt");
        symlink(&outside_file, parent.join("photo.txt")).expect("escape symlink should be created");

        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };
        let error =
            write_media_file(&storage_root, &request).expect_err("escape symlink should fail");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            !outside_file.exists(),
            "write should not create or follow the outside symlink target"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
        fs::remove_dir_all(&outside_dir).expect("temp outside dir should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn write_media_file_rejects_symlinked_storage_root_parent_when_creating_root() {
        use std::os::unix::fs::symlink;

        let temp_dir = std::env::temp_dir().join(format!(
            "blackbox-media-write-root-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-media-write-root-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        fs::create_dir_all(&temp_dir).expect("temp dir should be created");
        fs::create_dir_all(&outside_dir).expect("outside dir should be created");
        let storage_parent = temp_dir.join("storage-parent");
        symlink(&outside_dir, &storage_parent).expect("storage parent symlink should be created");
        let storage_root = storage_parent.join("storage-root");
        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };

        let error = write_media_file(&storage_root, &request)
            .expect_err("symlinked storage root parent should fail");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&storage_parent)
                .expect("storage parent symlink should remain")
                .file_type()
                .is_symlink(),
            "write must not replace or follow a symlinked storage root parent"
        );
        assert!(
            !outside_dir
                .join("storage-root/uploads/user/photo.txt")
                .exists(),
            "write must not create media files behind a symlinked storage root parent"
        );
        fs::remove_dir_all(&temp_dir).expect("temp dir should be removed");
        fs::remove_dir_all(&outside_dir).expect("outside dir should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn write_media_file_rejects_intermediate_parent_symlink() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-write-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let user_dir = storage_root.join("uploads/user");
        let redirect_dir = storage_root.join("uploads/redirect");
        fs::create_dir_all(&user_dir).expect("user dir should be created");
        fs::create_dir_all(&redirect_dir).expect("redirect dir should be created");
        let month_dir_symlink = user_dir.join("2026");
        symlink(&redirect_dir, &month_dir_symlink).expect("parent symlink should be created");

        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/2026/04/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };
        let error = write_media_file(&storage_root, &request)
            .expect_err("intermediate parent symlink should fail");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&month_dir_symlink)
                .expect("parent symlink should remain")
                .file_type()
                .is_symlink(),
            "write must not replace or follow an intermediate parent symlink"
        );
        assert!(
            !redirect_dir.join("04/photo.txt").exists(),
            "write must not materialize media through the symlinked parent"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn probe_media_file_visibility_reports_existing_file_size_without_writing() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-probe-{}", Uuid::new_v4()));
        let request = MediaFileWriteRequest {
            storage_path: "uploads/user/photo.txt".to_string(),
            content_bytes: b"hello".to_vec(),
        };
        write_media_file(&storage_root, &request).expect("write should succeed");

        let response = probe_media_file_visibility(
            &storage_root,
            &MediaFileVisibilityRequest {
                storage_path: request.storage_path,
            },
        )
        .expect("probe should succeed");

        assert!(response.exists);
        assert!(response.is_file);
        assert_eq!(response.byte_size, Some(5));
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn media_file_visibility_metadata_rejects_symlink_leaf_without_following_target() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-visibility-metadata-symlink-{}",
            Uuid::new_v4()
        ));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        let target = parent.join("target.txt");
        fs::write(&target, b"must-not-stat-through").expect("target file should be written");
        let symlink_path = parent.join("photo.txt");
        symlink(&target, &symlink_path).expect("same-root final symlink should be created");

        let error = media_file_visibility_metadata_no_follow(&symlink_path)
            .expect_err("visibility metadata must reject final symlink leaves");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&symlink_path)
                .expect("symlink should remain")
                .file_type()
                .is_symlink(),
            "visibility metadata must not remove or follow a symlink leaf"
        );
        assert_eq!(
            fs::read(&target).expect("target should remain visible"),
            b"must-not-stat-through"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[test]
    fn probe_media_file_visibility_is_missing_when_storage_root_is_absent() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-probe-{}", Uuid::new_v4()));

        let response = probe_media_file_visibility(
            &storage_root,
            &MediaFileVisibilityRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect("missing storage root should be a non-existing probe");

        assert!(!response.exists);
        assert!(!response.is_file);
        assert_eq!(response.byte_size, None);
    }

    #[test]
    fn probe_media_file_visibility_rejects_path_traversal() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-probe-{}", Uuid::new_v4()));

        let error = probe_media_file_visibility(
            &storage_root,
            &MediaFileVisibilityRequest {
                storage_path: "../outside.txt".to_string(),
            },
        )
        .expect_err("path traversal should be rejected");

        assert_eq!(error.to_string(), "Invalid storage path");
    }

    #[cfg(unix)]
    #[test]
    fn probe_media_file_visibility_rejects_existing_symlink_escape() {
        use std::os::unix::fs::symlink;

        let storage_root =
            std::env::temp_dir().join(format!("blackbox-media-probe-{}", Uuid::new_v4()));
        let outside_dir =
            std::env::temp_dir().join(format!("blackbox-media-outside-{}", Uuid::new_v4()));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        fs::create_dir_all(&outside_dir).expect("outside dir should be created");
        let outside_file = outside_dir.join("outside.txt");
        fs::write(&outside_file, b"outside").expect("outside file should be written");
        symlink(&outside_file, parent.join("photo.txt")).expect("escape symlink should be created");

        let error = probe_media_file_visibility(
            &storage_root,
            &MediaFileVisibilityRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect_err("escape symlink should fail");

        assert_eq!(error.to_string(), "Invalid storage path");
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
        fs::remove_dir_all(&outside_dir).expect("temp outside dir should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn probe_media_file_visibility_rejects_intermediate_parent_symlink() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-probe-parent-symlink-{}",
            Uuid::new_v4()
        ));
        let user_dir = storage_root.join("uploads/user");
        let redirect_dir = storage_root.join("uploads/redirect");
        fs::create_dir_all(&user_dir).expect("user dir should be created");
        fs::create_dir_all(redirect_dir.join("04")).expect("redirect month dir should be created");
        fs::write(redirect_dir.join("04/photo.txt"), b"must-not-serve")
            .expect("redirected media should be written");
        let parent_symlink = user_dir.join("2026");
        symlink(&redirect_dir, &parent_symlink).expect("parent symlink should be created");

        let error = probe_media_file_visibility(
            &storage_root,
            &MediaFileVisibilityRequest {
                storage_path: "uploads/user/2026/04/photo.txt".to_string(),
            },
        )
        .expect_err("intermediate parent symlink should be rejected");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&parent_symlink)
                .expect("parent symlink should remain")
                .file_type()
                .is_symlink(),
            "visibility probing must not replace or follow a parent symlink"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }

    #[cfg(unix)]
    #[test]
    fn probe_media_file_visibility_rejects_final_symlink_without_following_same_root_target() {
        use std::os::unix::fs::symlink;

        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-media-probe-final-symlink-{}",
            Uuid::new_v4()
        ));
        let parent = storage_root.join("uploads/user");
        fs::create_dir_all(&parent).expect("storage parent should be created");
        let target = parent.join("target.txt");
        fs::write(&target, b"must-not-serve").expect("target file should be written");
        let symlink_path = parent.join("photo.txt");
        symlink(&target, &symlink_path).expect("same-root final symlink should be created");

        let error = probe_media_file_visibility(
            &storage_root,
            &MediaFileVisibilityRequest {
                storage_path: "uploads/user/photo.txt".to_string(),
            },
        )
        .expect_err("final symlink should be rejected instead of followed");

        assert_eq!(error.to_string(), "Invalid storage path");
        assert!(
            fs::symlink_metadata(&symlink_path)
                .expect("symlink should remain")
                .file_type()
                .is_symlink(),
            "visibility probing must not remove a final symlink"
        );
        assert_eq!(
            fs::read(&target).expect("target should remain visible"),
            b"must-not-serve"
        );
        fs::remove_dir_all(&storage_root).expect("temp storage root should be removed");
    }
}
