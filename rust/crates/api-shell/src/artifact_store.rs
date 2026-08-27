use chrono::{DateTime, Utc};
use serde::Serialize;
use serde_json::Value;
use sqlx::{PgPool, Row};
use uuid::Uuid;

#[derive(Debug, Clone, Serialize)]
pub struct ArtifactRecord {
    pub id: Uuid,
    pub user_id: Uuid,
    pub kind: String,
    pub storage_key: String,
    pub filename: String,
    pub mime_type: String,
    pub byte_size: i64,
    pub checksum: String,
    pub status: String,
    pub metadata: Value,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub expires_at: Option<DateTime<Utc>>,
}

pub struct RegisterArtifact<'a> {
    pub user_id: Uuid,
    pub kind: &'a str,
    pub storage_key: &'a str,
    pub filename: &'a str,
    pub mime_type: &'a str,
    pub byte_size: i64,
    pub checksum: &'a str,
    pub metadata: &'a Value,
}

pub async fn register_artifact(
    pool: &PgPool,
    request: RegisterArtifact<'_>,
) -> Result<ArtifactRecord, sqlx::Error> {
    let row = sqlx::query(
        "INSERT INTO artifact_records
         (user_id, kind, storage_key, filename, mime_type, byte_size, checksum, status, metadata)
         VALUES ($1, $2, $3, $4, $5, $6, $7, 'ready', $8)
         RETURNING id, user_id, kind, storage_key, filename, mime_type, byte_size, checksum,
                   status, metadata, created_at, updated_at, expires_at",
    )
    .bind(request.user_id)
    .bind(request.kind)
    .bind(request.storage_key)
    .bind(request.filename)
    .bind(request.mime_type)
    .bind(request.byte_size)
    .bind(request.checksum)
    .bind(request.metadata)
    .fetch_one(pool)
    .await?;
    Ok(record_from_row(row))
}

pub async fn mark_artifact_status(
    pool: &PgPool,
    user_id: Uuid,
    storage_key: &str,
    status: &str,
) -> Result<bool, sqlx::Error> {
    let result = sqlx::query(
        "UPDATE artifact_records SET status = $3, updated_at = NOW()
         WHERE user_id = $1 AND storage_key = $2 AND status <> 'deleted'",
    )
    .bind(user_id)
    .bind(storage_key)
    .bind(status)
    .execute(pool)
    .await?;
    Ok(result.rows_affected() == 1)
}

pub async fn find_ready_artifact(
    pool: &PgPool,
    user_id: Uuid,
    kind: &str,
    storage_key: &str,
) -> Result<Option<ArtifactRecord>, sqlx::Error> {
    let row = sqlx::query(
        "SELECT id, user_id, kind, storage_key, filename, mime_type, byte_size, checksum,
                status, metadata, created_at, updated_at, expires_at
         FROM artifact_records
         WHERE user_id = $1 AND kind = $2 AND storage_key = $3 AND status = 'ready'
           AND (expires_at IS NULL OR expires_at > NOW())",
    )
    .bind(user_id)
    .bind(kind)
    .bind(storage_key)
    .fetch_optional(pool)
    .await?;
    Ok(row.map(record_from_row))
}

fn record_from_row(row: sqlx::postgres::PgRow) -> ArtifactRecord {
    ArtifactRecord {
        id: row.get("id"),
        user_id: row.get("user_id"),
        kind: row.get("kind"),
        storage_key: row.get("storage_key"),
        filename: row.get("filename"),
        mime_type: row.get("mime_type"),
        byte_size: row.get("byte_size"),
        checksum: row.get("checksum"),
        status: row.get("status"),
        metadata: row.get("metadata"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        expires_at: row.get("expires_at"),
    }
}
