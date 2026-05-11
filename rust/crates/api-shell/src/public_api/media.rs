use axum::{
    Json,
    extract::{Path, State},
};
use chrono::{DateTime, Utc};
use serde::Serialize;
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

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

#[cfg(test)]
mod tests {
    use axum::{
        extract::{Path, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use uuid::Uuid;

    use super::{
        MediaAssetRow, list_media_assets, list_media_assets_query, lookup_media_asset,
        lookup_media_asset_query, response_from_row,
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

    #[tokio::test]
    async fn list_media_assets_valid_request_reaches_db_pool_boundary() {
        let err = list_media_assets(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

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
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
