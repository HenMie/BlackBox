use std::{path::PathBuf, sync::Arc};

use async_trait::async_trait;
use chrono::{DateTime, SecondsFormat, Utc};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::{PgPool, Row};
use thiserror::Error;
use uuid::Uuid;

use crate::ExportHistoryJobContract;

const EXPORT_HISTORY_LOOKUP_LIMIT: i64 = 10;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportHistoryLookupRequest {
    pub user_id: Uuid,
}

#[derive(Debug, Error)]
pub enum ExportHistoryLookupError {
    #[error(transparent)]
    Database(#[from] sqlx::Error),
}

#[async_trait]
pub trait AsyncJobExportHistoryLookupPort: Send + Sync {
    async fn load_export_history(
        &self,
        request: &ExportHistoryLookupRequest,
    ) -> Result<Vec<ExportHistoryJobContract>, ExportHistoryLookupError>;
}

#[derive(Debug, Clone)]
pub struct SqlxAsyncJobExportHistoryLookupService {
    pool: PgPool,
    storage_root: PathBuf,
}

impl SqlxAsyncJobExportHistoryLookupService {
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
    ) -> ExportHistoryJobContract {
        let job_id = row.get::<Uuid, _>("id");
        let result = row.get::<Option<Value>, _>("result").unwrap_or(Value::Null);
        let result_object = result.as_object();
        let filename = result_object
            .and_then(|payload| payload.get("filename"))
            .and_then(Value::as_str)
            .map(str::to_string);
        let size_bytes = result_object
            .and_then(|payload| payload.get("size_bytes"))
            .and_then(Value::as_i64);
        let created_at = row
            .get::<DateTime<Utc>, _>("created_at")
            .to_rfc3339_opts(SecondsFormat::Secs, true);
        let updated_at = row
            .get::<Option<DateTime<Utc>>, _>("updated_at")
            .unwrap_or_else(|| row.get::<DateTime<Utc>, _>("created_at"))
            .to_rfc3339_opts(SecondsFormat::Secs, true);

        ExportHistoryJobContract {
            job_id: job_id.to_string(),
            status: row.get::<String, _>("status"),
            filename: filename.clone(),
            size_bytes,
            created_at,
            updated_at,
            error_message: row.get::<Option<String>, _>("error_message"),
            export_file_exists: filename.is_some()
                && self.export_file_path(user_id, job_id).exists(),
        }
    }
}

#[async_trait]
impl AsyncJobExportHistoryLookupPort for SqlxAsyncJobExportHistoryLookupService {
    async fn load_export_history(
        &self,
        request: &ExportHistoryLookupRequest,
    ) -> Result<Vec<ExportHistoryJobContract>, ExportHistoryLookupError> {
        let rows = sqlx::query(
            "SELECT id, status, result, error_message, created_at, updated_at
             FROM async_jobs
             WHERE user_id = $1
               AND job_type = 'export'
             ORDER BY created_at DESC
             LIMIT $2",
        )
        .bind(request.user_id)
        .bind(EXPORT_HISTORY_LOOKUP_LIMIT)
        .fetch_all(&self.pool)
        .await?;

        Ok(rows
            .into_iter()
            .map(|row| self.row_to_job_contract(row, request.user_id))
            .collect())
    }
}

pub fn build_async_job_export_history_lookup_service(
    database_url: &str,
    storage_path: &str,
) -> Result<Arc<dyn AsyncJobExportHistoryLookupPort>, ExportHistoryLookupError> {
    let pool = sqlx::postgres::PgPoolOptions::new().connect_lazy(database_url)?;
    Ok(Arc::new(SqlxAsyncJobExportHistoryLookupService::new(
        pool,
        PathBuf::from(storage_path),
    )))
}
