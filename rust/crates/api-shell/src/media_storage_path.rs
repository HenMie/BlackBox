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
    fs::create_dir_all(storage_root)?;
    Ok(storage_root.canonicalize()?)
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
        if current.exists() {
            let canonical_current = current.canonicalize()?;
            if !canonical_current.starts_with(canonical_root) {
                return Err(MediaFileError::InvalidStoragePath);
            }
            current = canonical_current;
        }
    }

    fs::create_dir_all(&current)?;
    let canonical_parent = current.canonicalize()?;
    if !canonical_parent.starts_with(canonical_root) {
        return Err(MediaFileError::InvalidStoragePath);
    }
    Ok(canonical_parent)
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
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(full_path)
        .map_err(|err| {
            if err.kind() == std::io::ErrorKind::AlreadyExists {
                MediaFileError::RefusingToOverwriteExistingFile
            } else {
                MediaFileError::Io(err)
            }
        })?;
    file.write_all(&request.content_bytes)?;
    Ok(MediaFileWriteResponseContract {
        storage_path: request.storage_path.clone(),
        bytes_written: request.content_bytes.len(),
    })
}

pub fn delete_media_file(
    storage_root: &Path,
    request: &MediaFileDeleteRequest,
) -> Result<MediaFileDeleteResponseContract, MediaFileError> {
    if relative_path_has_unsafe_component(&request.storage_path) {
        return Err(MediaFileError::InvalidStoragePath);
    }
    let canonical_root = match storage_root.canonicalize() {
        Ok(path) => path,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
            return Ok(MediaFileDeleteResponseContract {
                storage_path: request.storage_path.clone(),
                deleted: false,
            });
        }
        Err(err) => return Err(MediaFileError::Io(err)),
    };
    let relative_path = Path::new(&request.storage_path);
    let parent = relative_path
        .parent()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let filename = relative_path
        .file_name()
        .ok_or(MediaFileError::InvalidStoragePath)?;
    let canonical_parent = match canonical_root.join(parent).canonicalize() {
        Ok(path) => path,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
            return Ok(MediaFileDeleteResponseContract {
                storage_path: request.storage_path.clone(),
                deleted: false,
            });
        }
        Err(err) => return Err(MediaFileError::Io(err)),
    };
    if !canonical_parent.starts_with(&canonical_root) {
        return Err(MediaFileError::InvalidStoragePath);
    }
    let full_path = canonical_parent.join(filename);
    let metadata = match fs::symlink_metadata(&full_path) {
        Ok(metadata) => metadata,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {
            return Ok(MediaFileDeleteResponseContract {
                storage_path: request.storage_path.clone(),
                deleted: false,
            });
        }
        Err(err) => return Err(MediaFileError::Io(err)),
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

pub fn resolve_existing_media_storage_path(
    storage_root: &Path,
    relative_path: &str,
) -> Result<Option<PathBuf>, MediaFileError> {
    if relative_path_has_unsafe_component(relative_path) {
        return Err(MediaFileError::InvalidStoragePath);
    }
    let canonical_root = match storage_root.canonicalize() {
        Ok(path) => path,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(err) => return Err(MediaFileError::Io(err)),
    };
    let mut current = canonical_root.clone();
    let mut components = Path::new(relative_path).components().peekable();
    while let Some(component) = components.next() {
        let Component::Normal(part) = component else {
            return Err(MediaFileError::InvalidStoragePath);
        };
        current.push(part);

        if components.peek().is_none() {
            return match fs::symlink_metadata(&current) {
                Ok(metadata) if metadata.file_type().is_symlink() => {
                    Err(MediaFileError::InvalidStoragePath)
                }
                Ok(_) => {
                    let canonical_current = current.canonicalize()?;
                    if !canonical_current.starts_with(&canonical_root) {
                        return Err(MediaFileError::InvalidStoragePath);
                    }
                    Ok(Some(canonical_current))
                }
                Err(err) if err.kind() == std::io::ErrorKind::NotFound => Ok(None),
                Err(err) => Err(MediaFileError::Io(err)),
            };
        }

        if !current.exists() {
            return Ok(None);
        }
        let canonical_current = current.canonicalize()?;
        if !canonical_current.starts_with(&canonical_root) {
            return Err(MediaFileError::InvalidStoragePath);
        }
        current = canonical_current;
    }
    Ok(Some(current))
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
    let metadata = fs::metadata(full_path)?;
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

    use uuid::Uuid;

    use super::{
        MediaFileDeleteRequest, MediaFileVisibilityRequest, MediaFileWriteRequest,
        MediaStoragePathMaterializeRequest, MediaStoragePathValidationError, delete_media_file,
        materialize_media_storage_path, materialize_media_storage_path_with_parts,
        probe_media_file_visibility, resolve_media_storage_path_for_write, sanitize_media_filename,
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
