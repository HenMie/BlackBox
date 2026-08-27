use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row, postgres::PgRow};
use uuid::Uuid;

use crate::media_storage_path::media_relative_storage_path_is_safe;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaAssetCreateRequest {
    pub user_id: Uuid,
    pub filename: String,
    pub storage_path: String,
    pub mime_type: String,
    pub file_size: i64,
    pub checksum: String,
    pub width: Option<i32>,
    pub height: Option<i32>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaAssetCreateResponseContract {
    pub id: Uuid,
    pub user_id: Uuid,
    pub filename: String,
    pub storage_path: String,
    pub mime_type: String,
    pub file_size: i64,
    pub checksum: String,
    pub width: Option<i32>,
    pub height: Option<i32>,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaAssetDeleteRequest {
    pub user_id: Uuid,
    pub asset_id: Uuid,
    pub storage_path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaAssetDeleteResponseContract {
    pub asset_id: Uuid,
    pub storage_path: String,
    pub asset_deleted: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaAssetListRequest {
    pub user_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaAssetLookupRequest {
    pub asset_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MediaAssetListResponseContract {
    pub assets: Vec<MediaAssetCreateResponseContract>,
}

#[derive(Debug)]
pub enum MediaAssetError {
    InvalidInput(String),
    Database(sqlx::Error),
}

impl MediaAssetError {
    pub fn message(&self) -> String {
        match self {
            Self::InvalidInput(message) => message.clone(),
            Self::Database(err) => format!("Media asset operation failed: {err}"),
        }
    }
}

impl std::fmt::Display for MediaAssetError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.message())
    }
}

impl std::error::Error for MediaAssetError {}

impl From<sqlx::Error> for MediaAssetError {
    fn from(value: sqlx::Error) -> Self {
        Self::Database(value)
    }
}

fn media_asset_contract_from_row(row: PgRow) -> MediaAssetCreateResponseContract {
    MediaAssetCreateResponseContract {
        id: row.get("id"),
        user_id: row.get("user_id"),
        filename: row.get("filename"),
        storage_path: row.get("storage_path"),
        mime_type: row.get("mime_type"),
        file_size: row.get("file_size"),
        checksum: row.get("checksum"),
        width: row.get("width"),
        height: row.get("height"),
        created_at: row.get("created_at"),
    }
}

pub fn validate_media_asset_create_request(
    request: &MediaAssetCreateRequest,
) -> Result<(), MediaAssetError> {
    if request.user_id.is_nil() {
        return Err(MediaAssetError::InvalidInput(
            "media asset user_id is required".to_string(),
        ));
    }
    if request.filename.trim().is_empty() {
        return Err(MediaAssetError::InvalidInput(
            "filename is required".to_string(),
        ));
    }
    if !media_relative_storage_path_is_safe(&request.storage_path) {
        return Err(MediaAssetError::InvalidInput(
            "Invalid storage path".to_string(),
        ));
    }
    if request.mime_type.trim().is_empty() {
        return Err(MediaAssetError::InvalidInput(
            "mime_type is required".to_string(),
        ));
    }
    if request.file_size < 0 {
        return Err(MediaAssetError::InvalidInput(
            "file_size must be non-negative".to_string(),
        ));
    }
    if request.checksum.trim().is_empty() {
        return Err(MediaAssetError::InvalidInput(
            "checksum is required".to_string(),
        ));
    }
    if request.width.is_some_and(|value| value < 0) {
        return Err(MediaAssetError::InvalidInput(
            "width must be non-negative".to_string(),
        ));
    }
    if request.height.is_some_and(|value| value < 0) {
        return Err(MediaAssetError::InvalidInput(
            "height must be non-negative".to_string(),
        ));
    }
    if request.width.is_some() != request.height.is_some() {
        return Err(MediaAssetError::InvalidInput(
            "width and height must be provided together".to_string(),
        ));
    }
    Ok(())
}

pub fn validate_media_asset_delete_request(
    request: &MediaAssetDeleteRequest,
) -> Result<(), MediaAssetError> {
    if request.user_id.is_nil() {
        return Err(MediaAssetError::InvalidInput(
            "media asset user_id is required".to_string(),
        ));
    }
    if request.asset_id.is_nil() {
        return Err(MediaAssetError::InvalidInput(
            "media asset asset_id is required".to_string(),
        ));
    }
    if !media_relative_storage_path_is_safe(&request.storage_path) {
        return Err(MediaAssetError::InvalidInput(
            "Invalid storage path".to_string(),
        ));
    }
    Ok(())
}

pub fn validate_media_asset_list_request(
    request: &MediaAssetListRequest,
) -> Result<(), MediaAssetError> {
    if request.user_id.is_nil() {
        return Err(MediaAssetError::InvalidInput(
            "media asset user_id is required".to_string(),
        ));
    }
    Ok(())
}

pub fn validate_media_asset_lookup_request(
    request: &MediaAssetLookupRequest,
) -> Result<(), MediaAssetError> {
    if request.asset_id.is_nil() {
        return Err(MediaAssetError::InvalidInput(
            "media asset asset_id is required".to_string(),
        ));
    }
    Ok(())
}

pub async fn create_media_asset(
    pool: &PgPool,
    request: &MediaAssetCreateRequest,
) -> Result<MediaAssetCreateResponseContract, MediaAssetError> {
    validate_media_asset_create_request(request)?;
    let asset_id = Uuid::new_v4();
    let row = sqlx::query(
        "INSERT INTO media_assets
         (id, user_id, filename, storage_key, mime_type, file_size, checksum, width, height)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
         RETURNING id, user_id, filename, storage_key AS storage_path, mime_type, file_size, checksum, width, height, created_at",
    )
    .bind(asset_id)
    .bind(request.user_id)
    .bind(&request.filename)
    .bind(&request.storage_path)
    .bind(&request.mime_type)
    .bind(request.file_size)
    .bind(&request.checksum)
    .bind(request.width)
    .bind(request.height)
    .fetch_one(pool)
    .await?;

    Ok(media_asset_contract_from_row(row))
}

pub async fn delete_media_asset(
    pool: &PgPool,
    request: &MediaAssetDeleteRequest,
) -> Result<MediaAssetDeleteResponseContract, MediaAssetError> {
    validate_media_asset_delete_request(request)?;
    let result = sqlx::query(
        "DELETE FROM media_assets
         WHERE id = $1 AND user_id = $2 AND storage_key = $3",
    )
    .bind(request.asset_id)
    .bind(request.user_id)
    .bind(&request.storage_path)
    .execute(pool)
    .await?;

    Ok(MediaAssetDeleteResponseContract {
        asset_id: request.asset_id,
        storage_path: request.storage_path.clone(),
        asset_deleted: result.rows_affected() > 0,
    })
}

pub async fn list_media_assets(
    pool: &PgPool,
    request: &MediaAssetListRequest,
) -> Result<MediaAssetListResponseContract, MediaAssetError> {
    validate_media_asset_list_request(request)?;
    let rows = sqlx::query(
        "SELECT id, user_id, filename, storage_key AS storage_path, mime_type, file_size, checksum, width, height, created_at
         FROM media_assets
         WHERE user_id = $1
         ORDER BY created_at DESC",
    )
    .bind(request.user_id)
    .fetch_all(pool)
    .await?;

    Ok(MediaAssetListResponseContract {
        assets: rows
            .into_iter()
            .map(media_asset_contract_from_row)
            .collect(),
    })
}

pub async fn lookup_media_asset(
    pool: &PgPool,
    request: &MediaAssetLookupRequest,
) -> Result<Option<MediaAssetCreateResponseContract>, MediaAssetError> {
    validate_media_asset_lookup_request(request)?;
    let row = sqlx::query(
        "SELECT id, user_id, filename, storage_key AS storage_path, mime_type, file_size, checksum, width, height, created_at
         FROM media_assets
         WHERE id = $1",
    )
    .bind(request.asset_id)
    .fetch_optional(pool)
    .await?;

    Ok(row.map(media_asset_contract_from_row))
}

#[cfg(test)]
mod tests {
    use super::{
        MediaAssetCreateRequest, MediaAssetDeleteRequest, MediaAssetListRequest,
        MediaAssetLookupRequest, validate_media_asset_create_request,
        validate_media_asset_delete_request, validate_media_asset_list_request,
        validate_media_asset_lookup_request,
    };
    use uuid::Uuid;

    fn valid_request() -> MediaAssetCreateRequest {
        MediaAssetCreateRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            filename: "photo.png".to_string(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
                .to_string(),
            mime_type: "image/png".to_string(),
            file_size: 3,
            checksum: "abc123".to_string(),
            width: Some(1),
            height: Some(2),
        }
    }

    #[test]
    fn validates_media_asset_create_request() {
        validate_media_asset_create_request(&valid_request()).expect("request should be valid");
    }

    #[test]
    fn rejects_create_request_with_nil_user_id() {
        let mut request = valid_request();
        request.user_id = Uuid::nil();

        let error = validate_media_asset_create_request(&request)
            .expect_err("nil media asset user_id should fail before DB lookup");

        assert_eq!(error.message(), "media asset user_id is required");
    }

    #[test]
    fn rejects_traversal_storage_path() {
        let mut request = valid_request();
        request.storage_path = "uploads/../../secret.png".to_string();

        let error = validate_media_asset_create_request(&request).expect_err("path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }

    #[test]
    fn rejects_negative_dimensions() {
        let mut request = valid_request();
        request.width = Some(-1);

        let error = validate_media_asset_create_request(&request).expect_err("width should fail");
        assert_eq!(error.message(), "width must be non-negative");
    }

    #[test]
    fn rejects_unpaired_dimensions() {
        for (width, height) in [(Some(1), None), (None, Some(2))] {
            let mut request = valid_request();
            request.width = width;
            request.height = height;

            let error = validate_media_asset_create_request(&request)
                .expect_err("unpaired dimensions should fail");
            assert_eq!(
                error.message(),
                "width and height must be provided together"
            );
        }
    }

    #[test]
    fn validates_media_asset_delete_request() {
        let request = MediaAssetDeleteRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
                .to_string(),
        };

        validate_media_asset_delete_request(&request).expect("delete request should be valid");
    }

    #[test]
    fn rejects_delete_request_with_nil_identity() {
        let mut request = MediaAssetDeleteRequest {
            user_id: Uuid::nil(),
            asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
            storage_path: "uploads/00000000-0000-0000-0000-000000000123/2026/04/photo.png"
                .to_string(),
        };

        let error = validate_media_asset_delete_request(&request)
            .expect_err("nil delete user_id should fail before DB lookup");
        assert_eq!(error.message(), "media asset user_id is required");

        request.user_id = Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap();
        request.asset_id = Uuid::nil();
        let error = validate_media_asset_delete_request(&request)
            .expect_err("nil delete asset_id should fail before DB lookup");
        assert_eq!(error.message(), "media asset asset_id is required");
    }

    #[test]
    fn constructs_media_asset_list_request() {
        let request = MediaAssetListRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
        };

        assert_eq!(
            request.user_id,
            Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap()
        );
        validate_media_asset_list_request(&request).expect("list request should be valid");
    }

    #[test]
    fn rejects_list_request_with_nil_user_id() {
        let request = MediaAssetListRequest {
            user_id: Uuid::nil(),
        };

        let error = validate_media_asset_list_request(&request)
            .expect_err("nil list user_id should fail before DB lookup");
        assert_eq!(error.message(), "media asset user_id is required");
    }

    #[test]
    fn constructs_media_asset_lookup_request() {
        let request = MediaAssetLookupRequest {
            asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
        };

        assert_eq!(
            request.asset_id,
            Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap()
        );
        validate_media_asset_lookup_request(&request).expect("lookup request should be valid");
    }

    #[test]
    fn rejects_lookup_request_with_nil_asset_id() {
        let request = MediaAssetLookupRequest {
            asset_id: Uuid::nil(),
        };

        let error = validate_media_asset_lookup_request(&request)
            .expect_err("nil lookup asset_id should fail before DB lookup");
        assert_eq!(error.message(), "media asset asset_id is required");
    }

    #[test]
    fn rejects_delete_request_with_traversal_storage_path() {
        let request = MediaAssetDeleteRequest {
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000123").unwrap(),
            asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").unwrap(),
            storage_path: "uploads/../../secret.png".to_string(),
        };

        let error = validate_media_asset_delete_request(&request).expect_err("path should fail");
        assert_eq!(error.message(), "Invalid storage path");
    }
}
