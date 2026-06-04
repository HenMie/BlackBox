use axum::{
    Json,
    body::Body,
    extract::{Path, State},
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
use crate::app::AppState;
use crate::media_storage_path::{
    MediaFileError, MediaFileVisibilityRequest, probe_media_file_visibility,
    resolve_existing_media_storage_path,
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

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MediaResidualOwnershipGuard {
    pub detail: &'static str,
    pub current_owner: &'static str,
    pub rust_route_scope: &'static str,
    pub rollback_target: &'static str,
    pub required_gates: Vec<&'static str>,
    pub non_claims: Vec<&'static str>,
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
    "SELECT storage_path, mime_type FROM media_assets WHERE id = $1"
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

fn residual_ownership_guard() -> MediaResidualOwnershipGuard {
    MediaResidualOwnershipGuard {
        detail: "Media upload/delete remain Python-owned for /api/v1/media; Rust file-serving capability is registered separately with a residual delete guard",
        current_owner: "python",
        rust_route_scope: "guard-only for residual public media upload/delete and owner-evidence for Rust file-serving capability; no multipart parser ownership, public upload DB write ownership, public delete ownership, generated-image storage ownership, storage/artifact handoff, or route-family cutover",
        rollback_target: "DEFAULT_API_UPSTREAM / Python media router",
        required_gates: vec![
            "media upload route-owner transfer",
            "media delete route-owner transfer",
            "unauthenticated file-serving handoff approval",
            "generated-image storage owner transfer",
            "storage/artifact owner transfer",
            "route-owner approval",
            "storage-migration approval",
            "shadow-review approval",
        ],
        non_claims: vec![
            "not media upload route ownership",
            "not media delete route ownership",
            "not unauthenticated file-serving handoff",
            "not generated-image storage ownership transfer",
            "not storage/artifact ownership handoff",
            "not broad public /api cutover",
            "not Python retirement",
        ],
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

pub async fn list_media_assets(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<MediaAssetResponse>>, ApiError> {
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

    if !visibility.exists || !visibility.is_file {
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
    Ok(Response::from_parts(parts, Body::new(body)))
}

pub async fn upload_ownership_guard() -> (StatusCode, Json<MediaResidualOwnershipGuard>) {
    (
        StatusCode::NOT_IMPLEMENTED,
        Json(residual_ownership_guard()),
    )
}

pub async fn delete_ownership_guard(
    Path(_asset_id): Path<Uuid>,
) -> (StatusCode, Json<MediaResidualOwnershipGuard>) {
    (
        StatusCode::NOT_IMPLEMENTED,
        Json(residual_ownership_guard()),
    )
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        extract::{Path, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        MediaAssetRow, delete_ownership_guard, list_media_assets, list_media_assets_query,
        lookup_media_asset, lookup_media_asset_query, residual_ownership_guard, response_from_row,
        serve_media_file, serve_media_file_query, upload_ownership_guard,
    };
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

    fn ts(value: &str) -> DateTime<Utc> {
        value.parse().expect("timestamp should parse")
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
            "SELECT storage_path, mime_type FROM media_assets WHERE id = $1"
        );
        assert!(query.contains("storage_path"));
        assert!(!query.contains("user_id"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[tokio::test]
    async fn media_residual_upload_guard_keeps_python_owner_visible() {
        let (status, Json(guard)) = upload_ownership_guard().await;

        assert_eq!(status, StatusCode::NOT_IMPLEMENTED);
        assert_eq!(guard, residual_ownership_guard());
        assert_eq!(guard.current_owner, "python");
        assert!(
            guard
                .rust_route_scope
                .contains("no multipart parser ownership")
        );
        assert!(
            guard
                .non_claims
                .contains(&"not storage/artifact ownership handoff")
        );
    }

    #[tokio::test]
    async fn media_residual_delete_guard_keeps_python_owner_visible() {
        let (status, Json(guard)) = delete_ownership_guard(Path(
            Uuid::parse_str("00000000-0000-0000-0000-000000000735").expect("uuid should parse"),
        ))
        .await;

        assert_eq!(status, StatusCode::NOT_IMPLEMENTED);
        assert_eq!(guard, residual_ownership_guard());
        assert_eq!(guard.current_owner, "python");
        assert!(guard.rust_route_scope.contains("public delete ownership"));
        assert!(
            guard
                .non_claims
                .contains(&"not media delete route ownership")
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
}
