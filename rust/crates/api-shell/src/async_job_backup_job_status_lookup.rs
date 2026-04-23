use std::{path::PathBuf, sync::Arc};

use async_trait::async_trait;
use chrono::{DateTime, SecondsFormat, Utc};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{PgPool, Row};
use thiserror::Error;
use uuid::Uuid;

use crate::AsyncJobBackupStatusJobContract;

const SUPPORTED_PUBLIC_JOB_TYPES: [&str; 4] = ["backup", "export", "restore", "import"];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusMaterializeRequest {
    pub job: AsyncJobBackupStatusJobContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AsyncJobBackupStatusLookupRequest {
    pub user_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Error)]
pub enum AsyncJobBackupStatusLookupError {
    #[error("Async Job not found")]
    NotFound,
    #[error(transparent)]
    Database(#[from] sqlx::Error),
}

#[async_trait]
pub trait AsyncJobBackupStatusLookupPort: Send + Sync {
    async fn load_backup_job_status(
        &self,
        request: &AsyncJobBackupStatusLookupRequest,
    ) -> Result<AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError>;
}

#[derive(Debug, Clone)]
pub struct SqlxAsyncJobBackupStatusLookupService {
    pool: PgPool,
    storage_root: PathBuf,
}

impl SqlxAsyncJobBackupStatusLookupService {
    pub fn new(pool: PgPool, storage_root: PathBuf) -> Self {
        Self { pool, storage_root }
    }

    fn export_file_path(&self, user_id: Uuid, job_id: Uuid) -> PathBuf {
        self.storage_root
            .join("exports")
            .join(user_id.to_string())
            .join(format!("{job_id}.tar.gz"))
    }

    fn row_to_job_contract(
        &self,
        row: sqlx::postgres::PgRow,
        user_id: Uuid,
    ) -> AsyncJobBackupStatusJobContract {
        let job_id = row.get::<Uuid, _>("id");
        let job_type = row.get::<String, _>("job_type");
        let created_at = row
            .get::<DateTime<Utc>, _>("created_at")
            .to_rfc3339_opts(SecondsFormat::Secs, true);
        let updated_at = row
            .get::<Option<DateTime<Utc>>, _>("updated_at")
            .unwrap_or_else(|| row.get::<DateTime<Utc>, _>("created_at"))
            .to_rfc3339_opts(SecondsFormat::Secs, true);

        AsyncJobBackupStatusJobContract {
            id: job_id.to_string(),
            job_type: job_type.clone(),
            status: row.get::<String, _>("status"),
            result: row.get::<Option<Value>, _>("result").unwrap_or(Value::Null),
            error_message: row.get::<Option<String>, _>("error_message"),
            created_at,
            updated_at,
            export_file_exists: job_type == "export"
                && self.export_file_path(user_id, job_id).exists(),
        }
    }
}

#[async_trait]
impl AsyncJobBackupStatusLookupPort for SqlxAsyncJobBackupStatusLookupService {
    async fn load_backup_job_status(
        &self,
        request: &AsyncJobBackupStatusLookupRequest,
    ) -> Result<AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError> {
        let row = sqlx::query(
            "SELECT id, job_type, status, result, error_message, created_at, updated_at
             FROM async_jobs
             WHERE id = $1
               AND user_id = $2
               AND job_type = ANY($3)
             LIMIT 1",
        )
        .bind(request.job_id)
        .bind(request.user_id)
        .bind(SUPPORTED_PUBLIC_JOB_TYPES.to_vec())
        .fetch_optional(&self.pool)
        .await?
        .ok_or(AsyncJobBackupStatusLookupError::NotFound)?;

        Ok(self.row_to_job_contract(row, request.user_id))
    }
}

pub fn build_async_job_backup_status_lookup_service(
    database_url: &str,
    storage_path: &str,
) -> Result<Arc<dyn AsyncJobBackupStatusLookupPort>, AsyncJobBackupStatusLookupError> {
    let pool = sqlx::postgres::PgPoolOptions::new().connect_lazy(database_url)?;
    Ok(Arc::new(SqlxAsyncJobBackupStatusLookupService::new(
        pool,
        PathBuf::from(storage_path),
    )))
}

#[cfg(test)]
mod tests {
    use super::SUPPORTED_PUBLIC_JOB_TYPES;

    #[test]
    fn supported_public_job_types_include_backup() {
        assert_eq!(
            SUPPORTED_PUBLIC_JOB_TYPES,
            ["backup", "export", "restore", "import"]
        );
    }
}
