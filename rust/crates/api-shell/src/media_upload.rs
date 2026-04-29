use std::path::Path;

use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::media_asset::{
    MediaAssetCreateRequest, MediaAssetCreateResponseContract, MediaAssetDeleteRequest,
    MediaAssetDeleteResponseContract, MediaAssetError, create_media_asset, delete_media_asset,
    validate_media_asset_create_request, validate_media_asset_delete_request,
};
use crate::media_storage_path::{
    MediaFileDeleteRequest, MediaFileError, MediaFileWriteRequest, delete_media_file,
    write_media_file,
};
use sqlx::PgPool;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadCreateRequest {
    pub user_id: Uuid,
    pub filename: String,
    pub storage_path: String,
    pub mime_type: String,
    pub file_size: i64,
    pub checksum: String,
    pub width: Option<i32>,
    pub height: Option<i32>,
    pub content_bytes: Vec<u8>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadCreateResponseContract {
    pub asset: MediaAssetCreateResponseContract,
    pub bytes_written: usize,
    pub rollback_on_db_failure: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadDeleteRequest {
    pub user_id: Uuid,
    pub asset_id: Uuid,
    pub storage_path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaUploadDeleteResponseContract {
    pub asset: MediaAssetDeleteResponseContract,
    pub file_deleted: bool,
}

#[derive(Debug)]
pub enum MediaUploadError {
    InvalidInput(String),
    File(MediaFileError),
    Asset(MediaAssetError),
    AssetWithRollbackFailure {
        asset: MediaAssetError,
        rollback: MediaFileError,
    },
}

impl MediaUploadError {
    pub fn message(&self) -> String {
        match self {
            Self::InvalidInput(message) => message.clone(),
            Self::File(err) => err.message(),
            Self::Asset(err) => err.message(),
            Self::AssetWithRollbackFailure { asset, rollback } => format!(
                "{}; rollback failed after media file write: {}",
                asset.message(),
                rollback.message()
            ),
        }
    }
}

impl std::fmt::Display for MediaUploadError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.message())
    }
}

impl std::error::Error for MediaUploadError {}

impl From<MediaFileError> for MediaUploadError {
    fn from(value: MediaFileError) -> Self {
        Self::File(value)
    }
}

impl From<MediaAssetError> for MediaUploadError {
    fn from(value: MediaAssetError) -> Self {
        Self::Asset(value)
    }
}

pub fn validate_media_upload_create_request(
    request: &MediaUploadCreateRequest,
) -> Result<MediaAssetCreateRequest, MediaUploadError> {
    if request.file_size < 0 {
        return Err(MediaUploadError::InvalidInput(
            "file_size must be non-negative".to_string(),
        ));
    }
    if request.content_bytes.len() as i64 != request.file_size {
        return Err(MediaUploadError::InvalidInput(
            "content_bytes length must match file_size".to_string(),
        ));
    }

    let asset_request = MediaAssetCreateRequest {
        user_id: request.user_id,
        filename: request.filename.clone(),
        storage_path: request.storage_path.clone(),
        mime_type: request.mime_type.clone(),
        file_size: request.file_size,
        checksum: request.checksum.clone(),
        width: request.width,
        height: request.height,
    };
    validate_media_asset_create_request(&asset_request).map_err(MediaUploadError::Asset)?;
    Ok(asset_request)
}

pub fn validate_media_upload_delete_request(
    request: &MediaUploadDeleteRequest,
) -> Result<MediaAssetDeleteRequest, MediaUploadError> {
    let asset_request = MediaAssetDeleteRequest {
        user_id: request.user_id,
        asset_id: request.asset_id,
        storage_path: request.storage_path.clone(),
    };
    validate_media_asset_delete_request(&asset_request).map_err(MediaUploadError::Asset)?;
    Ok(asset_request)
}

pub async fn create_media_upload(
    pool: &PgPool,
    storage_root: &Path,
    request: &MediaUploadCreateRequest,
) -> Result<MediaUploadCreateResponseContract, MediaUploadError> {
    let asset_request = validate_media_upload_create_request(request)?;
    let file_response = write_media_file(
        storage_root,
        &MediaFileWriteRequest {
            storage_path: request.storage_path.clone(),
            content_bytes: request.content_bytes.clone(),
        },
    )?;

    match create_media_asset(pool, &asset_request).await {
        Ok(asset) => Ok(MediaUploadCreateResponseContract {
            asset,
            bytes_written: file_response.bytes_written,
            rollback_on_db_failure: true,
        }),
        Err(asset_error) => {
            let rollback_result = delete_media_file(
                storage_root,
                &MediaFileDeleteRequest {
                    storage_path: request.storage_path.clone(),
                },
            );
            match rollback_result {
                Ok(_) => Err(MediaUploadError::Asset(asset_error)),
                Err(rollback_error) => Err(MediaUploadError::AssetWithRollbackFailure {
                    asset: asset_error,
                    rollback: rollback_error,
                }),
            }
        }
    }
}

pub async fn delete_media_upload(
    pool: &PgPool,
    storage_root: &Path,
    request: &MediaUploadDeleteRequest,
) -> Result<MediaUploadDeleteResponseContract, MediaUploadError> {
    let asset_request = validate_media_upload_delete_request(request)?;
    let file_response = delete_media_file(
        storage_root,
        &MediaFileDeleteRequest {
            storage_path: request.storage_path.clone(),
        },
    )?;
    let asset_response = delete_media_asset(pool, &asset_request).await?;

    Ok(MediaUploadDeleteResponseContract {
        asset: asset_response,
        file_deleted: file_response.deleted,
    })
}

#[cfg(test)]
mod tests {
    use super::{
        MediaUploadCreateRequest, MediaUploadDeleteRequest, validate_media_upload_create_request,
        validate_media_upload_delete_request,
    };
    use uuid::Uuid;

    fn valid_request() -> MediaUploadCreateRequest {
        MediaUploadCreateRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            filename: "photo.png".to_string(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
                .to_string(),
            mime_type: "image/png".to_string(),
            file_size: 3,
            checksum: "abc123".to_string(),
            width: Some(1),
            height: Some(2),
            content_bytes: vec![1, 2, 3],
        }
    }

    fn valid_delete_request() -> MediaUploadDeleteRequest {
        MediaUploadDeleteRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
                .to_string(),
        }
    }

    #[test]
    fn validates_media_upload_create_request() {
        let asset = validate_media_upload_create_request(&valid_request())
            .expect("request should be valid");

        assert_eq!(asset.filename, "photo.png");
        assert_eq!(asset.file_size, 3);
    }

    #[test]
    fn rejects_content_length_mismatch() {
        let mut request = valid_request();
        request.content_bytes = vec![1, 2];

        let error = validate_media_upload_create_request(&request).expect_err("length should fail");
        assert_eq!(error.message(), "content_bytes length must match file_size");
    }

    #[test]
    fn rejects_unsafe_asset_storage_path() {
        let mut request = valid_request();
        request.storage_path = "uploads/../../secret.png".to_string();

        let error = validate_media_upload_create_request(&request).expect_err("path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }

    #[test]
    fn validates_media_upload_delete_request() {
        let asset = validate_media_upload_delete_request(&valid_delete_request())
            .expect("request should be valid");

        assert_eq!(asset.asset_id, valid_delete_request().asset_id);
        assert_eq!(asset.storage_path, valid_delete_request().storage_path);
    }

    #[test]
    fn rejects_media_upload_delete_traversal_path() {
        let mut request = valid_delete_request();
        request.storage_path = "uploads/../../secret.png".to_string();

        let error = validate_media_upload_delete_request(&request).expect_err("path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }
}
