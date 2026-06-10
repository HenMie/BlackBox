use axum::{
    Json,
    body::Body,
    extract::{DefaultBodyLimit, FromRequest, Multipart, Path, Request, State},
    http::{HeaderValue, StatusCode, header},
    response::Response,
};
use chrono::{DateTime, Utc};
use serde::Serialize;
use sqlx::{PgPool, Row};
use std::path::Path as FsPath;
use tower::ServiceExt;
use tower_http::services::ServeFile;
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};

const PUBLIC_UPLOAD_MULTIPART_ENVELOPE_BYTES: usize = 64 * 1024;
use crate::app::AppState;
use crate::media_asset::{
    MediaAssetError, MediaAssetListRequest, MediaAssetLookupRequest,
    validate_media_asset_list_request, validate_media_asset_lookup_request,
};
use crate::media_storage_path::{
    MediaFileError, MediaFileVisibilityRequest, MediaFileVisibilityResponseContract,
    probe_media_file_visibility, resolve_existing_media_storage_path,
};
use crate::media_upload::{
    MediaUploadCreateResponseContract, MediaUploadDeleteRequest, MediaUploadError,
    MediaUploadPublicRoutePrepareRequest, create_media_upload, delete_media_upload,
    materialize_media_upload_public_route_prepare, resolve_media_upload_public_route_mime_type,
};

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MediaAssetResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub filename: String,
    pub mime_type: String,
    pub file_size: i64,
    pub checksum: String,
    pub width: Option<i32>,
    pub height: Option<i32>,
}

#[derive(Debug, Clone)]
struct MediaAssetRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    filename: String,
    mime_type: String,
    file_size: i64,
    checksum: String,
    width: Option<i32>,
    height: Option<i32>,
}

#[derive(Debug, Clone)]
struct MediaFileRow {
    storage_path: String,
    mime_type: String,
    filename: String,
    file_size: i64,
}

struct MediaDeleteRow {
    storage_path: String,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn list_media_assets_query() -> &'static str {
    "SELECT id, created_at, filename, mime_type, file_size, checksum, width, height \
     FROM media_assets WHERE user_id = $1 ORDER BY created_at DESC"
}

fn lookup_media_asset_query() -> &'static str {
    "SELECT id, created_at, filename, mime_type, file_size, checksum, width, height \
     FROM media_assets WHERE id = $1 AND user_id = $2"
}

fn serve_media_file_query() -> &'static str {
    "SELECT storage_path, mime_type, filename, file_size FROM media_assets WHERE id = $1"
}

fn delete_media_asset_query() -> &'static str {
    "SELECT storage_path FROM media_assets WHERE id = $1 AND user_id = $2"
}

fn row_from_pg(row: sqlx::postgres::PgRow) -> MediaAssetRow {
    MediaAssetRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        filename: row.get("filename"),
        mime_type: row.get("mime_type"),
        file_size: row.get("file_size"),
        checksum: row.get("checksum"),
        width: row.get("width"),
        height: row.get("height"),
    }
}

fn file_row_from_pg(row: sqlx::postgres::PgRow) -> MediaFileRow {
    MediaFileRow {
        storage_path: row.get("storage_path"),
        mime_type: row.get("mime_type"),
        filename: row.get("filename"),
        file_size: row.get("file_size"),
    }
}

fn delete_row_from_pg(row: sqlx::postgres::PgRow) -> MediaDeleteRow {
    MediaDeleteRow {
        storage_path: row.get("storage_path"),
    }
}

fn response_from_row(row: MediaAssetRow) -> MediaAssetResponse {
    MediaAssetResponse {
        id: row.id,
        created_at: row.created_at,
        filename: row.filename,
        mime_type: row.mime_type,
        file_size: row.file_size,
        checksum: row.checksum,
        width: row.width,
        height: row.height,
    }
}

fn map_media_upload_error(err: MediaUploadError) -> ApiError {
    match err {
        MediaUploadError::InvalidInput(message) => ApiError::unprocessable(message),
        MediaUploadError::File(MediaFileError::InvalidStoragePath) => {
            ApiError::unprocessable("Invalid storage path")
        }
        MediaUploadError::File(MediaFileError::RefusingToOverwriteExistingFile) => {
            ApiError::unprocessable("Refusing to overwrite existing media file")
        }
        MediaUploadError::Asset(MediaAssetError::InvalidInput(message)) => {
            ApiError::unprocessable(message)
        }
        MediaUploadError::MessageMedia(crate::message_media::MessageMediaError::InvalidInput(
            message,
        )) => ApiError::unprocessable(message),
        err @ (MediaUploadError::File(MediaFileError::Io(_))
        | MediaUploadError::Asset(MediaAssetError::Database(_))
        | MediaUploadError::MessageMedia(
            crate::message_media::MessageMediaError::Database(_),
        )
        | MediaUploadError::AssetWithRollbackFailure { .. }
        | MediaUploadError::FileVisibilityWithRollbackFailure { .. }
        | MediaUploadError::MessageMediaWithRollbackFailure { .. }) => {
            ApiError::internal(err.message())
        }
    }
}

fn map_media_asset_error(err: MediaAssetError) -> ApiError {
    match err {
        MediaAssetError::InvalidInput(message) => ApiError::unprocessable(message),
        MediaAssetError::Database(_) => ApiError::internal(err.message()),
    }
}

fn map_media_file_visibility_error(err: MediaFileError) -> ApiError {
    match err {
        MediaFileError::InvalidStoragePath => ApiError::not_found("File not found on disk"),
        MediaFileError::RefusingToOverwriteExistingFile => {
            ApiError::internal("Failed to inspect media file")
        }
        MediaFileError::Io(_) => ApiError::internal("Failed to inspect media file"),
    }
}

fn content_disposition_filename(filename: &str) -> String {
    let sanitized = filename
        .chars()
        .map(|ch| match ch {
            '"' | '/' | '\\' | '\r' | '\n' => '_',
            ch if ch.is_ascii() && !ch.is_control() => ch,
            _ => '_',
        })
        .collect::<String>();

    if sanitized.trim().is_empty() {
        "download".to_string()
    } else {
        sanitized
    }
}

fn content_disposition_header(filename: &str) -> HeaderValue {
    HeaderValue::from_str(&format!(
        "attachment; filename=\"{}\"",
        content_disposition_filename(filename)
    ))
    .unwrap_or_else(|_| HeaderValue::from_static("attachment"))
}

fn media_file_visibility_matches_asset_row(
    asset: &MediaFileRow,
    visibility: &MediaFileVisibilityResponseContract,
) -> bool {
    let Ok(expected_size) = u64::try_from(asset.file_size) else {
        return false;
    };

    visibility.storage_path == asset.storage_path
        && visibility.exists
        && visibility.is_file
        && visibility.byte_size == Some(expected_size)
}

pub async fn list_media_assets(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<MediaAssetResponse>>, ApiError> {
    validate_media_asset_list_request(&MediaAssetListRequest { user_id: user.id })
        .map_err(map_media_asset_error)?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(list_media_assets_query())
        .bind(user.id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list media assets"))?;

    Ok(Json(
        rows.into_iter()
            .map(row_from_pg)
            .map(response_from_row)
            .collect(),
    ))
}

pub async fn lookup_media_asset(
    Path(asset_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MediaAssetResponse>, ApiError> {
    validate_media_asset_list_request(&MediaAssetListRequest { user_id: user.id })
        .map_err(map_media_asset_error)?;
    validate_media_asset_lookup_request(&MediaAssetLookupRequest { asset_id })
        .map_err(map_media_asset_error)?;
    let pool = db_pool(&state)?;
    let row = sqlx::query(lookup_media_asset_query())
        .bind(asset_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to look up media asset"))?
        .ok_or_else(|| ApiError::not_found("Media asset not found"))?;

    Ok(Json(response_from_row(row_from_pg(row))))
}

pub async fn serve_media_file(
    Path(asset_id): Path<Uuid>,
    State(state): State<AppState>,
) -> Result<Response, ApiError> {
    validate_media_asset_lookup_request(&MediaAssetLookupRequest { asset_id })
        .map_err(map_media_asset_error)?;
    let pool = db_pool(&state)?;
    let row = sqlx::query(serve_media_file_query())
        .bind(asset_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to look up media asset"))?
        .ok_or_else(|| ApiError::not_found("Media asset not found"))?;
    let asset = file_row_from_pg(row);

    let storage_root = FsPath::new(&state.storage_path);
    let visibility = probe_media_file_visibility(
        storage_root,
        &MediaFileVisibilityRequest {
            storage_path: asset.storage_path.clone(),
        },
    )
    .map_err(map_media_file_visibility_error)?;

    if !media_file_visibility_matches_asset_row(&asset, &visibility) {
        return Err(ApiError::not_found("File not found on disk"));
    }

    let Some(file_path) = resolve_existing_media_storage_path(storage_root, &asset.storage_path)
        .map_err(map_media_file_visibility_error)?
    else {
        return Err(ApiError::not_found("File not found on disk"));
    };

    let response = ServeFile::new(&file_path)
        .oneshot(
            axum::http::Request::builder()
                .uri("/api/v1/media/file")
                .body(Body::empty())
                .expect("request"),
        )
        .await
        .map_err(|_| ApiError::internal("Failed to serve media file"))?;

    let (mut parts, body) = response.into_parts();
    parts.headers.insert(
        header::CONTENT_TYPE,
        HeaderValue::from_str(&asset.mime_type)
            .map_err(|_| ApiError::internal("Failed to build media type header"))?,
    );
    parts.headers.insert(
        header::CONTENT_DISPOSITION,
        content_disposition_header(&asset.filename),
    );
    Ok(Response::from_parts(parts, Body::new(body)))
}

fn max_upload_bytes(state: &AppState) -> Result<usize, ApiError> {
    usize::try_from(state.max_upload_size_mb)
        .ok()
        .and_then(|mb| mb.checked_mul(1024 * 1024))
        .ok_or_else(|| ApiError::internal("Failed to compute upload size limit"))
}

fn multipart_body_limit_bytes(max_file_bytes: usize) -> Result<usize, ApiError> {
    max_file_bytes
        .checked_add(PUBLIC_UPLOAD_MULTIPART_ENVELOPE_BYTES)
        .ok_or_else(|| ApiError::internal("Failed to compute upload size limit"))
}

async fn parse_public_upload_multipart(
    mut request: Request,
    max_file_bytes: usize,
) -> Result<Multipart, ApiError> {
    let body_limit_bytes = multipart_body_limit_bytes(max_file_bytes)?;
    DefaultBodyLimit::max(body_limit_bytes).apply(&mut request);
    Multipart::from_request(request, &())
        .await
        .map_err(|err| ApiError::bad_request(err.to_string()))
}

async fn read_public_upload_file(
    mut multipart: Multipart,
    max_bytes: usize,
    max_upload_size_mb: u32,
) -> Result<(String, String, Vec<u8>), ApiError> {
    while let Some(mut field) = multipart
        .next_field()
        .await
        .map_err(|err| ApiError::bad_request(err.body_text()))?
    {
        if field.name() != Some("file") {
            continue;
        }

        let filename = field
            .file_name()
            .filter(|value| !value.trim().is_empty())
            .ok_or_else(|| ApiError::bad_request("Filename is required"))?
            .to_string();
        let declared_mime_type = field
            .content_type()
            .unwrap_or("application/octet-stream")
            .to_string();
        let mut data = Vec::new();

        while let Some(chunk) = field
            .chunk()
            .await
            .map_err(|err| ApiError::bad_request(err.body_text()))?
        {
            let new_len = data
                .len()
                .checked_add(chunk.len())
                .ok_or_else(|| ApiError::internal("Failed to read upload file"))?;
            if new_len > max_bytes {
                return Err(ApiError {
                    status: StatusCode::PAYLOAD_TOO_LARGE,
                    detail: format!("File exceeds maximum size of {max_upload_size_mb}MB"),
                });
            }
            data.extend_from_slice(&chunk);
        }

        if data.is_empty() {
            return Err(ApiError::bad_request("Empty file"));
        }

        return Ok((filename, declared_mime_type, data));
    }

    Err(ApiError::bad_request("Filename is required"))
}

fn response_from_upload_contract(
    response: MediaUploadCreateResponseContract,
) -> MediaAssetResponse {
    MediaAssetResponse {
        id: response.asset.id,
        created_at: response.asset.created_at,
        filename: response.asset.filename,
        mime_type: response.asset.mime_type,
        file_size: response.asset.file_size,
        checksum: response.asset.checksum,
        width: response.asset.width,
        height: response.asset.height,
    }
}

pub async fn upload_file(
    State(state): State<AppState>,
    user: AuthUser,
    request: Request,
) -> Result<(StatusCode, Json<MediaAssetResponse>), ApiError> {
    validate_media_asset_list_request(&MediaAssetListRequest { user_id: user.id })
        .map_err(map_media_asset_error)?;
    let max_bytes = max_upload_bytes(&state)?;
    let multipart = parse_public_upload_multipart(request, max_bytes).await?;
    let (filename, declared_mime_type, content_bytes) =
        read_public_upload_file(multipart, max_bytes, state.max_upload_size_mb).await?;
    let mime_type =
        resolve_media_upload_public_route_mime_type(&declared_mime_type, &content_bytes)
            .map_err(map_media_upload_error)?;
    let prepare =
        materialize_media_upload_public_route_prepare(&MediaUploadPublicRoutePrepareRequest {
            user_id: user.id,
            filename,
            mime_type,
            allowed_mime_prefixes: Vec::new(),
            file_size: i64::try_from(content_bytes.len())
                .map_err(|_| ApiError::bad_request("File exceeds maximum size"))?,
            checksum: None,
            width: None,
            height: None,
            content_bytes,
        })
        .map_err(map_media_upload_error)?;

    let pool = db_pool(&state)?;
    let upload_response = create_media_upload(
        pool,
        FsPath::new(&state.storage_path),
        &prepare.upload_request,
    )
    .await
    .map_err(map_media_upload_error)?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_upload_contract(upload_response)),
    ))
}

pub async fn delete_media(
    State(state): State<AppState>,
    user: AuthUser,
    Path(asset_id): Path<Uuid>,
) -> Result<StatusCode, ApiError> {
    validate_media_asset_list_request(&MediaAssetListRequest { user_id: user.id })
        .map_err(map_media_asset_error)?;
    validate_media_asset_lookup_request(&MediaAssetLookupRequest { asset_id })
        .map_err(map_media_asset_error)?;
    let pool = db_pool(&state)?;
    let row = sqlx::query(delete_media_asset_query())
        .bind(asset_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to look up media asset"))?
        .ok_or_else(|| ApiError::not_found("Media Asset not found"))?;
    let media = delete_row_from_pg(row);
    let response = delete_media_upload(
        pool,
        FsPath::new(&state.storage_path),
        &MediaUploadDeleteRequest {
            user_id: user.id,
            asset_id,
            storage_path: media.storage_path,
        },
    )
    .await
    .map_err(map_media_upload_error)?;

    if !response.asset.asset_deleted {
        return Err(ApiError::internal(
            "Rust media upload delete did not delete visible asset",
        ));
    }

    Ok(StatusCode::NO_CONTENT)
}

#[cfg(test)]
mod tests {
    use axum::{
        body::Body,
        extract::{Path, Request, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        MediaAssetRow, MediaFileRow, content_disposition_header, delete_media,
        delete_media_asset_query, list_media_assets, list_media_assets_query, lookup_media_asset,
        lookup_media_asset_query, map_media_upload_error, media_file_visibility_matches_asset_row,
        multipart_body_limit_bytes, parse_public_upload_multipart, read_public_upload_file,
        response_from_row, response_from_upload_contract, serve_media_file, serve_media_file_query,
        upload_file,
    };
    use crate::media_asset::{MediaAssetCreateResponseContract, MediaAssetError};
    use crate::media_storage_path::{MediaFileError, MediaFileVisibilityResponseContract};
    use crate::media_upload::{MediaUploadCreateResponseContract, MediaUploadError};
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000731").expect("uuid should parse"),
            email: "media@example.com".to_string(),
            username: "media".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: serde_json::json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn sample_user_with_id(id: Uuid) -> AuthUser {
        let mut user = sample_user();
        user.id = id;
        user
    }

    fn ts(value: &str) -> DateTime<Utc> {
        value.parse().expect("timestamp should parse")
    }

    fn multipart_request(filename: Option<&str>, mime_type: &str, content: &[u8]) -> Request {
        let boundary = "media-boundary";
        let filename_fragment = filename
            .map(|value| format!("; filename=\"{value}\""))
            .unwrap_or_default();
        let mut body = format!(
            "--{boundary}\r\nContent-Disposition: form-data; name=\"file\"{filename_fragment}\r\nContent-Type: {mime_type}\r\n\r\n"
        )
        .into_bytes();
        body.extend_from_slice(content);
        body.extend_from_slice(format!("\r\n--{boundary}--\r\n").as_bytes());
        axum::http::Request::builder()
            .method("POST")
            .uri("/api/v1/media/upload")
            .header(
                "content-type",
                format!("multipart/form-data; boundary={boundary}"),
            )
            .body(Body::from(body))
            .expect("request")
    }

    fn png_bytes_with_dimensions(width: u32, height: u32) -> Vec<u8> {
        let mut content_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR".to_vec();
        content_bytes.extend_from_slice(&width.to_be_bytes());
        content_bytes.extend_from_slice(&height.to_be_bytes());
        content_bytes.extend_from_slice(&[8, 2, 0, 0, 0, 0, 0, 0, 0]);
        content_bytes
    }

    #[test]
    fn media_asset_public_handler_prep_matches_python_response_shape() {
        let response = response_from_row(MediaAssetRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000732").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            filename: "photo.png".to_string(),
            mime_type: "image/png".to_string(),
            file_size: 1024,
            checksum: "abc123".to_string(),
            width: Some(100),
            height: Some(80),
        });

        assert_eq!(response.filename, "photo.png");
        assert_eq!(response.mime_type, "image/png");
        assert_eq!(response.file_size, 1024);
        assert_eq!(response.checksum, "abc123");
        assert_eq!(response.width, Some(100));
        assert_eq!(response.height, Some(80));
    }

    #[test]
    fn media_asset_public_handler_prep_keeps_storage_path_out_of_public_shape() {
        let query = list_media_assets_query();

        assert!(query.contains("FROM media_assets"));
        assert!(query.contains("WHERE user_id = $1"));
        assert!(query.contains("ORDER BY created_at DESC"));
        assert!(!query.contains("storage_path"));
        assert!(!query.contains("user_id,"));
    }

    #[test]
    fn media_asset_public_handler_prep_is_read_only_query_shape() {
        let query = list_media_assets_query();

        assert!(query.contains(
            "SELECT id, created_at, filename, mime_type, file_size, checksum, width, height"
        ));
        assert!(query.contains("FROM media_assets"));
        assert!(query.contains("WHERE user_id = $1"));
        assert!(query.contains("ORDER BY created_at DESC"));
        assert!(!query.contains("SELECT *"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn media_asset_public_handler_prep_lookup_query_is_read_only_query_shape() {
        let query = lookup_media_asset_query();

        assert!(query.contains(
            "SELECT id, created_at, filename, mime_type, file_size, checksum, width, height"
        ));
        assert!(query.contains("FROM media_assets"));
        assert!(query.contains("WHERE id = $1 AND user_id = $2"));
        assert!(!query.contains("SELECT *"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn media_asset_file_serving_query_matches_unauthenticated_python_lookup_boundary() {
        let query = serve_media_file_query();

        assert_eq!(
            query,
            "SELECT storage_path, mime_type, filename, file_size FROM media_assets WHERE id = $1"
        );
        assert!(query.contains("storage_path"));
        assert!(query.contains("filename"));
        assert!(query.contains("file_size"));
        assert!(!query.contains("user_id"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    fn media_file_row(file_size: i64) -> MediaFileRow {
        MediaFileRow {
            storage_path: "uploads/user/photo.png".to_string(),
            mime_type: "image/png".to_string(),
            filename: "photo.png".to_string(),
            file_size,
        }
    }

    fn media_file_visibility(
        storage_path: &str,
        exists: bool,
        is_file: bool,
        byte_size: Option<u64>,
    ) -> MediaFileVisibilityResponseContract {
        MediaFileVisibilityResponseContract {
            storage_path: storage_path.to_string(),
            exists,
            is_file,
            byte_size,
        }
    }

    #[test]
    fn media_file_serving_visibility_requires_db_file_size_match() {
        let asset = media_file_row(33);
        let visibility = media_file_visibility("uploads/user/photo.png", true, true, Some(33));

        assert!(media_file_visibility_matches_asset_row(&asset, &visibility));

        let mismatched_size = media_file_visibility("uploads/user/photo.png", true, true, Some(34));
        assert!(!media_file_visibility_matches_asset_row(
            &asset,
            &mismatched_size
        ));

        let missing_size = media_file_visibility("uploads/user/photo.png", true, true, None);
        assert!(!media_file_visibility_matches_asset_row(
            &asset,
            &missing_size
        ));
    }

    #[test]
    fn media_file_serving_visibility_rejects_missing_non_file_and_negative_asset_size() {
        let asset = media_file_row(33);

        let missing = media_file_visibility("uploads/user/photo.png", false, false, None);
        assert!(!media_file_visibility_matches_asset_row(&asset, &missing));

        let directory = media_file_visibility("uploads/user/photo.png", true, false, None);
        assert!(!media_file_visibility_matches_asset_row(&asset, &directory));

        let negative_size_asset = media_file_row(-1);
        let visible_file = media_file_visibility("uploads/user/photo.png", true, true, Some(0));
        assert!(!media_file_visibility_matches_asset_row(
            &negative_size_asset,
            &visible_file
        ));
    }

    #[test]
    fn media_file_serving_visibility_requires_same_storage_path() {
        let asset = media_file_row(33);
        let visibility = media_file_visibility("uploads/user/other.png", true, true, Some(33));

        assert!(!media_file_visibility_matches_asset_row(
            &asset,
            &visibility
        ));
    }

    #[test]
    fn media_file_serving_content_disposition_matches_safe_filename_boundary() {
        let header = content_disposition_header("some/path/猫\"photo.png");
        let header = header.to_str().expect("header should be ASCII");

        assert_eq!(header, "attachment; filename=\"some_path___photo.png\"");

        let fallback = content_disposition_header("\r\n");
        let fallback = fallback.to_str().expect("header should be ASCII");
        assert_eq!(fallback, "attachment; filename=\"__\"");
    }

    #[test]
    fn media_asset_delete_query_keeps_same_user_lookup_before_composite_delete() {
        let query = delete_media_asset_query();

        assert_eq!(
            query,
            "SELECT storage_path FROM media_assets WHERE id = $1 AND user_id = $2"
        );
        assert!(query.contains("storage_path"));
        assert!(query.contains("user_id = $2"));
        assert!(!query.contains("SELECT *"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn media_upload_contract_response_matches_public_shape_without_storage_path() {
        let response = response_from_upload_contract(MediaUploadCreateResponseContract {
            asset: MediaAssetCreateResponseContract {
                id: Uuid::parse_str("00000000-0000-0000-0000-000000000736")
                    .expect("uuid should parse"),
                user_id: sample_user().id,
                filename: "photo.png".to_string(),
                storage_path: "uploads/user/photo.png".to_string(),
                mime_type: "image/png".to_string(),
                file_size: 24,
                checksum: "abc123".to_string(),
                width: Some(1),
                height: Some(2),
                created_at: ts("2026-01-01T00:00:00Z"),
            },
            bytes_written: 24,
            rollback_on_db_failure: true,
        });

        assert_eq!(response.filename, "photo.png");
        assert_eq!(response.mime_type, "image/png");
        assert_eq!(response.file_size, 24);
        assert_eq!(response.width, Some(1));
        assert_eq!(response.height, Some(2));
    }

    #[test]
    fn media_upload_error_mapping_keeps_server_failures_internal() {
        let validation = map_media_upload_error(MediaUploadError::InvalidInput(
            "content_bytes are required".to_string(),
        ));
        assert_eq!(validation.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(validation.detail, "content_bytes are required");

        let invalid_asset = map_media_upload_error(MediaUploadError::Asset(
            MediaAssetError::InvalidInput("checksum is required".to_string()),
        ));
        assert_eq!(invalid_asset.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(invalid_asset.detail, "checksum is required");

        let file_failure = map_media_upload_error(MediaUploadError::File(MediaFileError::Io(
            std::io::Error::other("disk unavailable"),
        )));
        assert_eq!(file_failure.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert!(file_failure.detail.contains("Media file operation failed"));

        let database_failure = map_media_upload_error(MediaUploadError::Asset(
            MediaAssetError::Database(sqlx::Error::PoolClosed),
        ));
        assert_eq!(database_failure.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert!(
            database_failure
                .detail
                .contains("Media asset operation failed")
        );
    }

    #[tokio::test]
    async fn list_media_assets_valid_request_reaches_db_pool_boundary() {
        let err = list_media_assets(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_media_assets_rejects_nil_user_id_before_db_pool_boundary() {
        let err = list_media_assets(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user_with_id(Uuid::nil()),
        )
        .await
        .expect_err("nil user_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset user_id is required");
    }

    #[tokio::test]
    async fn lookup_media_asset_valid_request_reaches_db_pool_boundary() {
        let err = lookup_media_asset(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000733").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn lookup_media_asset_rejects_nil_asset_id_before_db_pool_boundary() {
        let err = lookup_media_asset(
            Path(Uuid::nil()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("nil asset_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset asset_id is required");
    }

    #[tokio::test]
    async fn lookup_media_asset_rejects_nil_user_id_before_db_pool_boundary() {
        let err = lookup_media_asset(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000733").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user_with_id(Uuid::nil()),
        )
        .await
        .expect_err("nil user_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset user_id is required");
    }

    #[tokio::test]
    async fn serve_media_file_valid_request_reaches_db_pool_boundary_without_auth() {
        let err = serve_media_file(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000734").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn serve_media_file_rejects_nil_asset_id_before_db_pool_boundary() {
        let err = serve_media_file(
            Path(Uuid::nil()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
        )
        .await
        .expect_err("nil asset_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset asset_id is required");
    }

    #[tokio::test]
    async fn delete_media_valid_request_reaches_db_pool_boundary_after_same_user_gate_shape() {
        let err = delete_media(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000735").expect("uuid should parse"),
            ),
        )
        .await
        .expect_err("valid delete should reach db pool boundary without configured DB");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn delete_media_rejects_nil_asset_id_before_db_pool_boundary() {
        let err = delete_media(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Path(Uuid::nil()),
        )
        .await
        .expect_err("nil asset_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset asset_id is required");
    }

    #[tokio::test]
    async fn delete_media_rejects_nil_user_id_before_db_pool_boundary() {
        let err = delete_media(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user_with_id(Uuid::nil()),
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000735").expect("uuid should parse"),
            ),
        )
        .await
        .expect_err("nil user_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset user_id is required");
    }

    #[test]
    fn public_upload_multipart_body_limit_allows_bounded_form_envelope_over_file_limit() {
        assert_eq!(multipart_body_limit_bytes(1).expect("limit"), 65_537);
        assert_eq!(
            multipart_body_limit_bytes(50 * 1024 * 1024).expect("limit"),
            50 * 1024 * 1024 + 64 * 1024
        );
    }

    #[tokio::test]
    async fn public_upload_multipart_rejects_missing_filename() {
        let request = multipart_request(None, "image/png", &png_bytes_with_dimensions(1, 2));
        let multipart = parse_public_upload_multipart(request, 1024)
            .await
            .expect("multipart should parse");
        let err = read_public_upload_file(multipart, 1024, 50)
            .await
            .expect_err("missing filename should reject before DB/file writes");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Filename is required");
    }

    #[tokio::test]
    async fn public_upload_multipart_rejects_empty_file() {
        let request = multipart_request(Some("photo.png"), "image/png", &[]);
        let multipart = parse_public_upload_multipart(request, 1024)
            .await
            .expect("multipart should parse");
        let err = read_public_upload_file(multipart, 1024, 50)
            .await
            .expect_err("empty upload should reject before DB/file writes");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Empty file");
    }

    #[tokio::test]
    async fn public_upload_accepts_file_at_exact_limit_despite_multipart_envelope() {
        let request = multipart_request(Some("note.txt"), "text/plain", b"abc");
        let multipart = parse_public_upload_multipart(request, 3)
            .await
            .expect("multipart envelope should not consume file-byte limit");
        let (filename, declared_mime_type, data) = read_public_upload_file(multipart, 3, 1)
            .await
            .expect("file bytes at the exact limit should pass");

        assert_eq!(filename, "note.txt");
        assert_eq!(declared_mime_type, "text/plain");
        assert_eq!(data, b"abc");
    }

    #[tokio::test]
    async fn public_upload_multipart_rejects_oversize_file_before_materializing() {
        let request = multipart_request(Some("photo.png"), "image/png", b"abc");
        let multipart = parse_public_upload_multipart(request, 1024)
            .await
            .expect("multipart should parse");
        let err = read_public_upload_file(multipart, 2, 1)
            .await
            .expect_err("oversize upload should reject before DB/file writes");

        assert_eq!(err.status, StatusCode::PAYLOAD_TOO_LARGE);
        assert_eq!(err.detail, "File exceeds maximum size of 1MB");
    }

    #[tokio::test]
    async fn upload_file_rejects_nil_user_id_before_multipart_or_db_boundary() {
        let request = Request::builder()
            .method("POST")
            .uri("/api/v1/media/upload")
            .body(Body::empty())
            .expect("request");
        let err = upload_file(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user_with_id(Uuid::nil()),
            request,
        )
        .await
        .expect_err("nil user_id should reject before multipart parsing or DB access");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset user_id is required");
    }

    #[tokio::test]
    async fn upload_file_valid_multipart_reaches_db_pool_boundary_after_rust_prepare() {
        let request = multipart_request(
            Some("some/path/photo.png"),
            "image/png",
            &png_bytes_with_dimensions(1, 2),
        );
        let err = upload_file(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            request,
        )
        .await
        .expect_err("valid public upload should reach db pool boundary without configured DB");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn upload_file_resolves_detected_mime_before_db_pool() {
        let request = multipart_request(
            Some("photo.png"),
            "image/jpeg",
            &png_bytes_with_dimensions(1, 2),
        );
        let err = upload_file(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            request,
        )
        .await
        .expect_err("valid detected public upload should reach DB boundary without configured DB");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn upload_file_rejects_multipart_mime_signature_drift_before_db_pool() {
        let request = multipart_request(Some("photo.png"), "image/png", b"not-a-png");
        let err = upload_file(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            request,
        )
        .await
        .expect_err("known MIME with unknown signature should reject before DB/file writes");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "content_bytes do not match mime_type: unknown signature"
        );
    }
}
