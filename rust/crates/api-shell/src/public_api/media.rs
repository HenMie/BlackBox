use axum::{
    Json,
    body::Body,
    extract::{DefaultBodyLimit, FromRequest, Multipart, Path, Query, Request, State},
    http::{HeaderMap, HeaderValue, Method, StatusCode, header},
    response::Response,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use sqlx::{PgPool, Row};
use std::path::{Path as FsPath, PathBuf};
use tower::ServiceExt;
use tower_http::services::ServeFile;
use uuid::Uuid;

use super::cursor::{TimestampCursor, decode as decode_cursor, encode as encode_cursor, page_size};
use super::{
    error::{ApiError, ErrorBody},
    idempotency::{
        Claim as IdempotencyClaim, abandon as abandon_idempotency, claim as claim_idempotency,
        complete as complete_idempotency, request_hash, required_key,
    },
    middleware::AuthUser,
};

const PUBLIC_UPLOAD_MULTIPART_ENVELOPE_BYTES: usize = 64 * 1024;
const MEDIA_UPLOAD_INSPECTION_BYTES: usize = 1024 * 1024;
use crate::app::AppState;
use crate::artifact_store::{RegisterArtifact, mark_artifact_status, register_artifact};
use crate::filesystem_storage::{FilesystemStoragePort, LocalFilesystemStorage};
use crate::media_asset::{
    MediaAssetCreateRequest, MediaAssetError, MediaAssetListRequest, MediaAssetLookupRequest,
    create_media_asset, validate_media_asset_list_request, validate_media_asset_lookup_request,
};
use crate::media_storage_path::{
    MediaFileError, MediaFileVisibilityRequest, MediaFileVisibilityResponseContract,
    MediaStoragePathMaterializeRequest, materialize_media_storage_path,
    probe_media_file_visibility,
};
use crate::media_upload::{
    MediaUploadCreateResponseContract, MediaUploadDeleteRequest, MediaUploadError,
    default_media_upload_allowed_mime_prefixes, delete_media_upload,
    detect_image_dimensions_from_bytes, resolve_media_upload_public_route_mime_type,
    validate_media_upload_same_user_storage_path,
};

#[derive(Debug, Deserialize, Serialize, PartialEq, Eq, utoipa::ToSchema)]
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

/// Multipart form payload for [`upload_file`]: a single `file` part.
#[derive(Debug, utoipa::ToSchema)]
pub struct MediaUploadForm {
    #[schema(format = Binary)]
    #[allow(dead_code)]
    file: String,
}

#[derive(Debug, Deserialize, Default)]
pub struct MediaListQuery {
    pub cursor: Option<String>,
    pub limit: Option<u32>,
}

#[derive(Debug, Serialize, PartialEq, Eq, utoipa::ToSchema)]
pub struct MediaPageResponse {
    pub items: Vec<MediaAssetResponse>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    #[schema(required = false)]
    pub total_count: Option<i64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    #[schema(required = false)]
    pub total_bytes: Option<i64>,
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
     FROM media_assets WHERE user_id = $1 \
       AND ($2::timestamptz IS NULL OR (created_at, id) < ($2, $3)) \
     ORDER BY created_at DESC, id DESC LIMIT $4"
}

fn media_assets_summary_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT AS total_count, COALESCE(SUM(file_size), 0)::BIGINT AS total_bytes \
     FROM media_assets WHERE user_id = $1"
}

fn lookup_media_asset_query() -> &'static str {
    "SELECT id, created_at, filename, mime_type, file_size, checksum, width, height \
     FROM media_assets WHERE id = $1 AND user_id = $2"
}

fn serve_media_file_query() -> &'static str {
    "SELECT storage_key AS storage_path, mime_type, filename, file_size FROM media_assets WHERE id = $1 AND user_id = $2"
}

fn delete_media_asset_query() -> &'static str {
    "SELECT storage_key AS storage_path FROM media_assets WHERE id = $1 AND user_id = $2"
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

fn map_media_file_error(err: MediaFileError) -> ApiError {
    match err {
        MediaFileError::InvalidStoragePath => ApiError::unprocessable("Invalid storage path"),
        MediaFileError::RefusingToOverwriteExistingFile => {
            ApiError::conflict("Storage key already exists")
        }
        MediaFileError::Io(error) => {
            ApiError::internal(format!("Storage operation failed: {error}"))
        }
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

#[utoipa::path(
    get,
    path = "/api/v1/media",
    tag = "media",
    params(
        ("cursor" = Option<String>, Query, description = "Opaque cursor returned by the previous page"),
        ("limit" = Option<u32>, Query, description = "Page size (default 50, max 100)"),
    ),
    responses(
        (status = 200, description = "Paginated media assets owned by the current user with optional total count and byte size summary", body = MediaPageResponse),
        (status = 400, description = "Invalid cursor or limit", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_media_assets(
    Query(query): Query<MediaListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MediaPageResponse>, ApiError> {
    validate_media_asset_list_request(&MediaAssetListRequest { user_id: user.id })
        .map_err(map_media_asset_error)?;
    let pool = db_pool(&state)?;
    let limit = page_size(query.limit)?;
    let cursor = decode_cursor(query.cursor.as_deref())?;
    let cursor_timestamp = cursor.as_ref().map(|cursor| cursor.timestamp);
    let cursor_id = cursor.as_ref().map(|cursor| cursor.id);
    let rows = sqlx::query(list_media_assets_query())
        .bind(user.id)
        .bind(cursor_timestamp)
        .bind(cursor_id)
        .bind(i64::from(limit) + 1)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list media assets"))?;
    let summary_row = sqlx::query(media_assets_summary_query())
        .bind(user.id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to summarize media assets"))?;
    let total_count: i64 = summary_row.get("total_count");
    let total_bytes: i64 = summary_row.get("total_bytes");
    let mut rows = rows.into_iter().map(row_from_pg).collect::<Vec<_>>();
    let has_more = rows.len() > limit as usize;
    if has_more {
        rows.truncate(limit as usize);
    }
    let next_cursor = if has_more {
        rows.last()
            .map(|row| {
                encode_cursor(&TimestampCursor {
                    timestamp: row.created_at,
                    id: row.id,
                })
            })
            .transpose()?
    } else {
        None
    };
    let items = rows.into_iter().map(response_from_row).collect();

    Ok(Json(MediaPageResponse {
        items,
        next_cursor,
        has_more,
        total_count: Some(total_count),
        total_bytes: Some(total_bytes),
    }))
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

fn resolve_owned_media_file_for_serve(
    storage_root: &FsPath,
    user_id: Uuid,
    asset: &MediaFileRow,
) -> Result<PathBuf, ApiError> {
    validate_media_upload_same_user_storage_path(user_id, &asset.storage_path)
        .map_err(|_| ApiError::not_found("File not found on disk"))?;

    let storage = LocalFilesystemStorage::new(storage_root);
    let visibility = probe_media_file_visibility(
        storage_root,
        &MediaFileVisibilityRequest {
            storage_path: asset.storage_path.clone(),
        },
    )
    .map_err(map_media_file_visibility_error)?;

    if !media_file_visibility_matches_asset_row(asset, &visibility) {
        return Err(ApiError::not_found("File not found on disk"));
    }

    let Some(file_path) = storage
        .resolve_read(&asset.storage_path)
        .map_err(map_media_file_visibility_error)?
    else {
        return Err(ApiError::not_found("File not found on disk"));
    };

    Ok(file_path)
}

#[utoipa::path(
    get,
    path = "/api/v1/media/{media_id}",
    tag = "media",
    params(("media_id" = Uuid, Path, description = "Media asset id")),
    responses(
        (status = 200, description = "Raw file bytes; Content-Type matches the asset `mime_type`", content_type = "*/*"),
        (status = 206, description = "Partial content when the request carries a satisfiable `Range` header", content_type = "*/*"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Media asset or file not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn serve_media_file(
    Path(asset_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    method: Method,
    headers: HeaderMap,
) -> Result<Response, ApiError> {
    validate_media_asset_list_request(&MediaAssetListRequest { user_id: user.id })
        .map_err(map_media_asset_error)?;
    validate_media_asset_lookup_request(&MediaAssetLookupRequest { asset_id })
        .map_err(map_media_asset_error)?;
    let pool = db_pool(&state)?;
    let row = sqlx::query(serve_media_file_query())
        .bind(asset_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to look up media asset"))?
        .ok_or_else(|| ApiError::not_found("Media asset not found"))?;
    let asset = file_row_from_pg(row);

    validate_media_upload_same_user_storage_path(user.id, &asset.storage_path)
        .map_err(|_| ApiError::not_found("File not found on disk"))?;
    let file_path =
        resolve_owned_media_file_for_serve(FsPath::new(&state.storage_path), user.id, &asset)?;

    // Forward the client method and headers so ServeFile can honor
    // Range / conditional request semantics (206, 304, ...).
    let mut serve_request = axum::http::Request::builder()
        .method(method)
        .uri("/api/v1/media/file")
        .body(Body::empty())
        .expect("request");
    *serve_request.headers_mut() = headers;
    let response = ServeFile::new(&file_path)
        .oneshot(serve_request)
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

#[derive(Debug)]
struct StreamedUpload {
    filename: String,
    mime_type: String,
    storage_key: String,
    file_size: i64,
    checksum: String,
    width: Option<i32>,
    height: Option<i32>,
}

async fn stream_public_upload_file(
    mut multipart: Multipart,
    max_bytes: usize,
    max_upload_size_mb: u32,
    user_id: Uuid,
    storage: &dyn FilesystemStoragePort,
) -> Result<StreamedUpload, ApiError> {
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
        let mut inspection = Vec::new();
        let mut staged = None;
        let mut storage_key = None;
        let mut hasher = Sha256::new();
        let mut file_size = 0_usize;

        while let Some(chunk) = field
            .chunk()
            .await
            .map_err(|err| ApiError::bad_request(err.body_text()))?
        {
            let new_len = file_size
                .checked_add(chunk.len())
                .ok_or_else(|| ApiError::internal("Failed to read upload file"))?;
            if new_len > max_bytes {
                return Err(ApiError {
                    status: StatusCode::PAYLOAD_TOO_LARGE,
                    detail: format!("File exceeds maximum size of {max_upload_size_mb}MB"),
                    code: None,
                });
            }
            file_size = new_len;
            hasher.update(&chunk);
            if staged.is_none() {
                inspection.extend_from_slice(&chunk);
                if inspection.len() < MEDIA_UPLOAD_INSPECTION_BYTES {
                    continue;
                }
                let mime_type =
                    resolve_media_upload_public_route_mime_type(&declared_mime_type, &inspection)
                        .map_err(map_media_upload_error)?;
                let key = materialize_media_storage_path(&MediaStoragePathMaterializeRequest {
                    user_id,
                    filename: filename.clone(),
                    detected_mime_type: Some(mime_type),
                    allowed_mime_prefixes: default_media_upload_allowed_mime_prefixes(),
                })
                .map_err(|error| ApiError::bad_request(error.message()))?
                .storage_path;
                let mut writer = storage.begin_write(&key).map_err(map_media_file_error)?;
                writer
                    .write_chunk(&inspection)
                    .map_err(map_media_file_error)?;
                staged = Some(writer);
                storage_key = Some(key);
                continue;
            }
            staged
                .as_mut()
                .expect("staged upload writer exists")
                .write_chunk(&chunk)
                .map_err(map_media_file_error)?;
        }

        if file_size == 0 {
            return Err(ApiError::bad_request("Empty file"));
        }
        let mime_type =
            resolve_media_upload_public_route_mime_type(&declared_mime_type, &inspection)
                .map_err(map_media_upload_error)?;
        if staged.is_none() {
            let key = materialize_media_storage_path(&MediaStoragePathMaterializeRequest {
                user_id,
                filename: filename.clone(),
                detected_mime_type: Some(mime_type.clone()),
                allowed_mime_prefixes: default_media_upload_allowed_mime_prefixes(),
            })
            .map_err(|error| ApiError::bad_request(error.message()))?
            .storage_path;
            let mut writer = storage.begin_write(&key).map_err(map_media_file_error)?;
            writer
                .write_chunk(&inspection)
                .map_err(map_media_file_error)?;
            staged = Some(writer);
            storage_key = Some(key);
        }
        staged
            .expect("staged upload writer exists")
            .commit()
            .map_err(map_media_file_error)?;
        let (width, height) = detect_image_dimensions_from_bytes(&inspection)
            .map(|(width, height)| (Some(width), Some(height)))
            .unwrap_or((None, None));

        return Ok(StreamedUpload {
            filename,
            mime_type,
            storage_key: storage_key.expect("streamed upload storage key exists"),
            file_size: i64::try_from(file_size)
                .map_err(|_| ApiError::bad_request("File exceeds maximum size"))?,
            checksum: format!("{:x}", hasher.finalize()),
            width,
            height,
        });
    }

    Err(ApiError::bad_request("Filename is required"))
}

#[cfg(test)]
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
        let mime_type = field
            .content_type()
            .unwrap_or("application/octet-stream")
            .to_string();
        let mut bytes = Vec::new();
        while let Some(chunk) = field
            .chunk()
            .await
            .map_err(|err| ApiError::bad_request(err.body_text()))?
        {
            let new_len = bytes
                .len()
                .checked_add(chunk.len())
                .ok_or_else(|| ApiError::internal("Failed to read upload file"))?;
            if new_len > max_bytes {
                return Err(ApiError {
                    status: StatusCode::PAYLOAD_TOO_LARGE,
                    detail: format!("File exceeds maximum size of {max_upload_size_mb}MB"),
                    code: None,
                });
            }
            bytes.extend_from_slice(&chunk);
        }
        if bytes.is_empty() {
            return Err(ApiError::bad_request("Empty file"));
        }
        return Ok((filename, mime_type, bytes));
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

#[utoipa::path(
    post,
    path = "/api/v1/media/upload",
    tag = "media",
    params(
        ("Idempotency-Key" = String, Header, description = "Idempotency key scoped to the upload; replays return the stored response for 24h"),
    ),
    request_body(content = MediaUploadForm, content_type = "multipart/form-data"),
    responses(
        (status = 201, description = "Media asset created", body = MediaAssetResponse),
        (status = 400, description = "Missing or invalid Idempotency-Key, or invalid upload", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 413, description = "Upload exceeds the configured size limit", body = ErrorBody),
        (status = 409, description = "Idempotency-Key replay conflict", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn upload_file(
    State(state): State<AppState>,
    user: AuthUser,
    headers: HeaderMap,
    request: Request,
) -> Result<(StatusCode, Json<MediaAssetResponse>), ApiError> {
    validate_media_asset_list_request(&MediaAssetListRequest { user_id: user.id })
        .map_err(map_media_asset_error)?;
    let pool = db_pool(&state)?;
    let max_bytes = max_upload_bytes(&state)?;
    let multipart = parse_public_upload_multipart(request, max_bytes).await?;
    let storage = LocalFilesystemStorage::new(&state.storage_path);
    let streamed = stream_public_upload_file(
        multipart,
        max_bytes,
        state.max_upload_size_mb,
        user.id,
        &storage,
    )
    .await?;
    let upload_hash = request_hash(&serde_json::json!({
        "filename": &streamed.filename,
        "mime_type": &streamed.mime_type,
        "file_size": streamed.file_size,
        "checksum": &streamed.checksum,
    }))?;
    let idempotency_key = required_key(&headers)?;
    let mut claim_tx = pool.begin().await?;
    match claim_idempotency(
        &mut claim_tx,
        user.id,
        "media.upload",
        &idempotency_key,
        &upload_hash,
    )
    .await?
    {
        IdempotencyClaim::New => claim_tx.commit().await?,
        IdempotencyClaim::Replay { status, body } => {
            claim_tx.commit().await?;
            storage
                .delete(&streamed.storage_key)
                .map_err(map_media_file_error)?;
            let response: MediaAssetResponse = serde_json::from_value(body)
                .map_err(|_| ApiError::internal("Stored media idempotent response is invalid"))?;
            return Ok((status, Json(response)));
        }
    }
    let asset = create_media_asset(
        pool,
        &MediaAssetCreateRequest {
            user_id: user.id,
            filename: streamed.filename,
            storage_path: streamed.storage_key.clone(),
            mime_type: streamed.mime_type,
            file_size: streamed.file_size,
            checksum: streamed.checksum,
            width: streamed.width,
            height: streamed.height,
        },
    )
    .await;
    let asset = match asset {
        Ok(asset) => asset,
        Err(error) => {
            storage
                .delete(&streamed.storage_key)
                .map_err(map_media_file_error)?;
            let mut tx = pool.begin().await?;
            abandon_idempotency(&mut tx, user.id, "media.upload", &idempotency_key).await?;
            tx.commit().await?;
            return Err(map_media_asset_error(error));
        }
    };
    let response = response_from_upload_contract(MediaUploadCreateResponseContract {
        asset,
        bytes_written: usize::try_from(streamed.file_size)
            .map_err(|_| ApiError::internal("Stored media size is invalid"))?,
        rollback_on_db_failure: true,
    });
    let artifact_metadata = serde_json::json!({"media_asset_id": response.id});
    if let Err(error) = register_artifact(
        pool,
        RegisterArtifact {
            user_id: user.id,
            kind: "media",
            storage_key: &streamed.storage_key,
            filename: &response.filename,
            mime_type: &response.mime_type,
            byte_size: response.file_size,
            checksum: &response.checksum,
            metadata: &artifact_metadata,
        },
    )
    .await
    {
        let _ = sqlx::query("DELETE FROM media_assets WHERE id = $1 AND user_id = $2")
            .bind(response.id)
            .bind(user.id)
            .execute(pool)
            .await;
        let _ = storage.delete(&streamed.storage_key);
        let mut tx = pool.begin().await?;
        abandon_idempotency(&mut tx, user.id, "media.upload", &idempotency_key).await?;
        tx.commit().await?;
        return Err(ApiError::internal(format!(
            "Failed to register media artifact: {error}"
        )));
    }
    let mut complete_tx = pool.begin().await?;
    complete_idempotency(
        &mut complete_tx,
        user.id,
        "media.upload",
        &idempotency_key,
        StatusCode::CREATED,
        &response,
    )
    .await?;
    complete_tx.commit().await?;
    Ok((StatusCode::CREATED, Json(response)))
}

#[utoipa::path(
    delete,
    path = "/api/v1/media/{media_id}",
    tag = "media",
    params(("media_id" = Uuid, Path, description = "Media asset id")),
    responses(
        (status = 204, description = "Media asset deleted"),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Media asset not found", body = ErrorBody),
        (status = 422, description = "Validation failed", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
            storage_path: media.storage_path.clone(),
        },
    )
    .await
    .map_err(map_media_upload_error)?;

    if !response.asset.asset_deleted {
        return Err(ApiError::internal(
            "Rust media upload delete did not delete visible asset",
        ));
    }

    mark_artifact_status(pool, user.id, &media.storage_path, "deleted")
        .await
        .map_err(|_| ApiError::internal("Failed to update media artifact status"))?;

    Ok(StatusCode::NO_CONTENT)
}

#[cfg(test)]
mod tests {
    use axum::{
        body::Body,
        extract::{Path, Request, State},
        http::{HeaderMap, HeaderValue, Method, StatusCode},
    };
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        MediaAssetRow, MediaFileRow, content_disposition_header, delete_media,
        delete_media_asset_query, list_media_assets, list_media_assets_query, lookup_media_asset,
        lookup_media_asset_query, map_media_upload_error, media_file_visibility_matches_asset_row,
        multipart_body_limit_bytes, parse_public_upload_multipart, read_public_upload_file,
        resolve_owned_media_file_for_serve, response_from_row, response_from_upload_contract,
        serve_media_file, serve_media_file_query, stream_public_upload_file, upload_file,
    };
    use crate::filesystem_storage::LocalFilesystemStorage;
    use crate::media_asset::{MediaAssetCreateResponseContract, MediaAssetError};
    use crate::media_storage_path::{MediaFileError, MediaFileVisibilityResponseContract};
    use crate::media_upload::{MediaUploadCreateResponseContract, MediaUploadError};
    use crate::{app::AppState, public_api::middleware::AuthUser};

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
    fn media_asset_public_handler_prep_matches_current_response_shape() {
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
    fn media_assets_summary_query_is_read_only_and_user_scoped() {
        let query = super::media_assets_summary_query();
        assert!(query.contains("COUNT(*)"));
        assert!(query.contains("SUM(file_size)"));
        assert!(query.contains("WHERE user_id = $1"));
        assert!(!query.contains("storage_path"));
    }

    #[test]
    fn media_page_response_omits_optional_summary_when_absent() {
        let page = super::MediaPageResponse {
            items: vec![],
            next_cursor: None,
            has_more: false,
            total_count: None,
            total_bytes: None,
        };
        let json = serde_json::to_value(&page).expect("serializes");
        assert!(json.get("total_count").is_none());
        assert!(json.get("total_bytes").is_none());

        let with_summary = super::MediaPageResponse {
            items: vec![],
            next_cursor: None,
            has_more: false,
            total_count: Some(3),
            total_bytes: Some(2048),
        };
        let json_summary = serde_json::to_value(&with_summary).expect("serializes");
        assert_eq!(json_summary["total_count"], 3);
        assert_eq!(json_summary["total_bytes"], 2048);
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
    fn media_asset_file_serving_query_is_scoped_to_the_authenticated_owner() {
        let query = serve_media_file_query();

        assert_eq!(
            query,
            "SELECT storage_key AS storage_path, mime_type, filename, file_size FROM media_assets WHERE id = $1 AND user_id = $2"
        );
        assert!(query.contains("storage_path"));
        assert!(query.contains("filename"));
        assert!(query.contains("file_size"));
        assert!(query.contains("user_id = $2"));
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
            "SELECT storage_key AS storage_path FROM media_assets WHERE id = $1 AND user_id = $2"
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
            axum::extract::Query(super::MediaListQuery::default()),
            State(AppState::test_stub()),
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
            axum::extract::Query(super::MediaListQuery::default()),
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
            sample_user_with_id(Uuid::nil()),
        )
        .await
        .expect_err("nil user_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset user_id is required");
    }

    #[tokio::test]
    async fn serve_media_file_valid_request_reaches_db_pool_boundary_with_auth() {
        let err = serve_media_file(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000734").expect("uuid should parse"),
            ),
            State(AppState::test_stub()),
            sample_user(),
            Method::GET,
            HeaderMap::new(),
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
            State(AppState::test_stub()),
            sample_user(),
            Method::GET,
            HeaderMap::new(),
        )
        .await
        .expect_err("nil asset_id should reject before DB pool boundary");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "media asset asset_id is required");
    }

    #[tokio::test]
    async fn delete_media_valid_request_reaches_db_pool_boundary_after_same_user_gate_shape() {
        let err = delete_media(
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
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
            State(AppState::test_stub()),
            sample_user_with_id(Uuid::nil()),
            HeaderMap::from_iter([(
                "idempotency-key".parse().unwrap(),
                HeaderValue::from_static("media-test"),
            )]),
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
            State(AppState::test_stub()),
            sample_user(),
            HeaderMap::from_iter([(
                "idempotency-key".parse().unwrap(),
                HeaderValue::from_static("media-test"),
            )]),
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
            State(AppState::test_stub()),
            sample_user(),
            HeaderMap::from_iter([(
                "idempotency-key".parse().unwrap(),
                HeaderValue::from_static("media-test"),
            )]),
            request,
        )
        .await
        .expect_err("valid detected public upload should reach DB boundary without configured DB");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn streamed_upload_rejects_multipart_mime_signature_drift_before_file_write() {
        let request = multipart_request(Some("photo.png"), "image/png", b"not-a-png");
        let multipart = parse_public_upload_multipart(request, 1024)
            .await
            .expect("multipart should parse");
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-invalid-media-upload-{}",
            Uuid::new_v4().simple()
        ));
        let storage = LocalFilesystemStorage::new(&storage_root);
        let err = stream_public_upload_file(multipart, 1024, 1, sample_user().id, &storage)
            .await
            .expect_err("known MIME with unknown signature should reject before file writes");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "content_bytes do not match mime_type: unknown signature"
        );
        assert!(!storage_root.exists());
    }

    #[test]
    fn serve_media_file_storage_key_allows_owned_upload_and_rejects_cross_user_or_traversal() {
        let storage_root = std::env::temp_dir().join(format!(
            "blackbox-serve-media-confinement-{}",
            Uuid::new_v4().simple()
        ));
        let owner_id = sample_user().id;
        let other_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000799").expect("uuid should parse");

        let owner_key = format!("uploads/{owner_id}/2026/04/abcd1234_photo.png");
        let other_key = format!("uploads/{other_id}/2026/04/abcd1234_secret.png");
        let backup_key = format!("backups/{other_id}/2026-04-01.tar.gz");
        let payload = b"owned-media-bytes";

        for rel in [&owner_key, &other_key, &backup_key] {
            let full = storage_root.join(rel);
            std::fs::create_dir_all(full.parent().expect("parent")).expect("create dir");
            std::fs::write(&full, payload).expect("write fixture");
        }

        let owned_asset = MediaFileRow {
            storage_path: owner_key.clone(),
            mime_type: "image/png".to_string(),
            filename: "photo.png".to_string(),
            file_size: payload.len() as i64,
        };
        let resolved = resolve_owned_media_file_for_serve(&storage_root, owner_id, &owned_asset)
            .expect("owned upload path should resolve");
        assert!(resolved.ends_with("abcd1234_photo.png"));

        for rejected_key in [
            other_key,
            backup_key,
            "../etc/passwd".to_string(),
            "/etc/passwd".to_string(),
            format!("uploads/{owner_id}/2026/04/..\\secret.png"),
            format!("uploads/{owner_id}/2026/04/."),
            format!("uploads/{owner_id}/2026/04/bad\0name.png"),
        ] {
            let asset = MediaFileRow {
                storage_path: rejected_key.clone(),
                mime_type: "image/png".to_string(),
                filename: "secret.png".to_string(),
                file_size: payload.len() as i64,
            };
            let err = resolve_owned_media_file_for_serve(&storage_root, owner_id, &asset)
                .expect_err(&format!(
                    "serve_media_file must reject storage_key: {rejected_key:?}"
                ));
            assert_eq!(err.status, StatusCode::NOT_FOUND);
        }

        #[cfg(unix)]
        {
            let outside_file = storage_root.join("outside.txt");
            std::fs::write(&outside_file, payload).expect("write outside file");
            let symlink_key = format!("uploads/{owner_id}/2026/04/abcd1234_link.png");
            std::os::unix::fs::symlink(&outside_file, storage_root.join(&symlink_key))
                .expect("create symlink");
            let symlink_asset = MediaFileRow {
                storage_path: symlink_key,
                mime_type: "image/png".to_string(),
                filename: "link.png".to_string(),
                file_size: payload.len() as i64,
            };
            let err = resolve_owned_media_file_for_serve(&storage_root, owner_id, &symlink_asset)
                .expect_err("serve_media_file must reject symlink storage_key");
            assert_eq!(err.status, StatusCode::NOT_FOUND);
        }

        let _ = std::fs::remove_dir_all(&storage_root);
    }
}
