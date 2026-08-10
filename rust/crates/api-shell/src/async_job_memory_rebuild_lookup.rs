use std::sync::Arc;

use async_trait::async_trait;
use chrono::{DateTime, SecondsFormat, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use sqlx::{PgPool, Row};
use thiserror::Error;
use uuid::Uuid;

use crate::effective_active_message_queries::memory_rebuild_message_count_query;
use crate::{MemoryRebuildControlPlaneJobContract, MemoryRebuildEstimateContract};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildActiveLookupRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildStatusLookupRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildEstimateLookupRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRebuildCancelLookupRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Error)]
pub enum MemoryRebuildLookupError {
    #[error("Ai Character not found")]
    CharacterNotFound,
    #[error("Job not found")]
    NotFound,
    #[error("Job not found or not cancellable")]
    CancelNotFound,
    #[error(transparent)]
    Database(#[from] sqlx::Error),
}

#[async_trait]
pub trait MemoryRebuildLookupPort: Send + Sync {
    async fn ensure_character_owned(
        &self,
        user_id: Uuid,
        character_id: Uuid,
    ) -> Result<(), MemoryRebuildLookupError>;

    async fn load_active_memory_rebuild_job(
        &self,
        request: &MemoryRebuildActiveLookupRequest,
    ) -> Result<Option<MemoryRebuildControlPlaneJobContract>, MemoryRebuildLookupError>;

    async fn load_memory_rebuild_job_status(
        &self,
        request: &MemoryRebuildStatusLookupRequest,
    ) -> Result<MemoryRebuildControlPlaneJobContract, MemoryRebuildLookupError>;

    async fn load_memory_rebuild_estimate(
        &self,
        request: &MemoryRebuildEstimateLookupRequest,
    ) -> Result<MemoryRebuildEstimateContract, MemoryRebuildLookupError>;

    async fn load_memory_rebuild_cancel_payload(
        &self,
        request: &MemoryRebuildCancelLookupRequest,
    ) -> Result<Map<String, Value>, MemoryRebuildLookupError>;
}

#[derive(Debug, Clone)]
pub struct SqlxMemoryRebuildLookupService {
    pool: PgPool,
}

impl SqlxMemoryRebuildLookupService {
    pub fn new(pool: PgPool) -> Self {
        Self { pool }
    }

    fn row_to_job_contract(
        row: sqlx::postgres::PgRow,
    ) -> Result<MemoryRebuildControlPlaneJobContract, MemoryRebuildLookupError> {
        let payload = row
            .get::<Option<Value>, _>("payload")
            .unwrap_or(Value::Null);
        let mode = payload
            .get("mode")
            .and_then(Value::as_str)
            .unwrap_or("unknown")
            .to_string();
        let created_at = row
            .get::<DateTime<Utc>, _>("created_at")
            .to_rfc3339_opts(SecondsFormat::Secs, true);
        let updated_at = row
            .get::<Option<DateTime<Utc>>, _>("updated_at")
            .unwrap_or_else(|| row.get::<DateTime<Utc>, _>("created_at"))
            .to_rfc3339_opts(SecondsFormat::Secs, true);

        Ok(MemoryRebuildControlPlaneJobContract {
            job_id: row.get::<Uuid, _>("id").to_string(),
            status: row.get::<String, _>("status"),
            mode,
            result: row.get::<Option<Value>, _>("result").unwrap_or(Value::Null),
            error_message: row.get::<Option<String>, _>("error_message"),
            created_at,
            updated_at,
        })
    }

    fn count_table_fill_batches(
        total_messages: u64,
        context_depth: u64,
        update_frequency: u64,
    ) -> u64 {
        if total_messages == 0 {
            return 0;
        }

        let _window = std::cmp::max(2, context_depth.saturating_mul(2));
        let step = std::cmp::max(2, update_frequency.saturating_mul(2));
        total_messages / step
    }
}

fn memory_rebuild_status_lookup_query() -> &'static str {
    "SELECT id, status, payload, result, error_message, created_at, updated_at
     FROM async_jobs
     WHERE id = $1
       AND user_id = $2
       AND job_type = 'memory_rebuild'
       AND payload->>'character_id' = $3
     LIMIT 1"
}

#[async_trait]
impl MemoryRebuildLookupPort for SqlxMemoryRebuildLookupService {
    async fn ensure_character_owned(
        &self,
        user_id: Uuid,
        character_id: Uuid,
    ) -> Result<(), MemoryRebuildLookupError> {
        let row = sqlx::query(
            "SELECT id
             FROM ai_characters
             WHERE id = $1
               AND user_id = $2
             LIMIT 1",
        )
        .bind(character_id)
        .bind(user_id)
        .fetch_optional(&self.pool)
        .await?;

        if row.is_some() {
            Ok(())
        } else {
            Err(MemoryRebuildLookupError::CharacterNotFound)
        }
    }

    async fn load_active_memory_rebuild_job(
        &self,
        request: &MemoryRebuildActiveLookupRequest,
    ) -> Result<Option<MemoryRebuildControlPlaneJobContract>, MemoryRebuildLookupError> {
        let row = sqlx::query(
            "SELECT id, status, payload, result, error_message, created_at, updated_at
             FROM async_jobs
             WHERE job_type = 'memory_rebuild'
               AND user_id = $1
               AND payload->>'character_id' = $2
             ORDER BY created_at DESC
             LIMIT 1",
        )
        .bind(request.user_id)
        .bind(request.character_id.to_string())
        .fetch_optional(&self.pool)
        .await?;

        row.map(Self::row_to_job_contract).transpose()
    }

    async fn load_memory_rebuild_job_status(
        &self,
        request: &MemoryRebuildStatusLookupRequest,
    ) -> Result<MemoryRebuildControlPlaneJobContract, MemoryRebuildLookupError> {
        let row = sqlx::query(memory_rebuild_status_lookup_query())
            .bind(request.job_id)
            .bind(request.user_id)
            .bind(request.character_id.to_string())
            .fetch_optional(&self.pool)
            .await?
            .ok_or(MemoryRebuildLookupError::NotFound)?;

        Self::row_to_job_contract(row)
    }

    async fn load_memory_rebuild_estimate(
        &self,
        request: &MemoryRebuildEstimateLookupRequest,
    ) -> Result<MemoryRebuildEstimateContract, MemoryRebuildLookupError> {
        let conversation_count = sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(id)
             FROM conversations
             WHERE user_id = $1
               AND character_id = $2
               AND status = 'active'",
        )
        .bind(request.user_id)
        .bind(request.character_id)
        .fetch_one(&self.pool)
        .await?;

        let message_count_query = memory_rebuild_message_count_query();
        let message_count = sqlx::query_scalar::<_, i64>(&message_count_query)
            .bind(request.user_id)
            .bind(request.character_id)
            .fetch_one(&self.pool)
            .await?;

        let config = sqlx::query(
            "SELECT context_depth, update_frequency
             FROM auto_fill_configs
             WHERE user_id = $1
               AND character_id = $2
             LIMIT 1",
        )
        .bind(request.user_id)
        .bind(request.character_id)
        .fetch_optional(&self.pool)
        .await?;

        let context_depth = config
            .as_ref()
            .map(|row| row.get::<i32, _>("context_depth"))
            .unwrap_or(3)
            .max(0) as u64;
        let update_frequency = config
            .as_ref()
            .map(|row| row.get::<i32, _>("update_frequency"))
            .unwrap_or(1)
            .max(0) as u64;
        let message_count = message_count.max(0) as u64;

        Ok(MemoryRebuildEstimateContract {
            conversation_count: conversation_count.max(0) as u64,
            message_count,
            context_depth,
            update_frequency,
            table_fill_batches: Self::count_table_fill_batches(
                message_count,
                context_depth,
                update_frequency,
            ),
        })
    }

    async fn load_memory_rebuild_cancel_payload(
        &self,
        request: &MemoryRebuildCancelLookupRequest,
    ) -> Result<Map<String, Value>, MemoryRebuildLookupError> {
        let row = sqlx::query(
            "SELECT payload
             FROM async_jobs
             WHERE id = $1
               AND user_id = $2
               AND job_type = 'memory_rebuild'
               AND status = ANY($3)
             LIMIT 1",
        )
        .bind(request.job_id)
        .bind(request.user_id)
        .bind(vec!["pending", "running"])
        .fetch_optional(&self.pool)
        .await?
        .ok_or(MemoryRebuildLookupError::CancelNotFound)?;

        let payload = row
            .get::<Option<Value>, _>("payload")
            .and_then(|value| value.as_object().cloned())
            .unwrap_or_default();

        if payload.get("character_id").and_then(Value::as_str)
            != Some(&request.character_id.to_string())
        {
            return Err(MemoryRebuildLookupError::CancelNotFound);
        }

        Ok(payload)
    }
}

pub fn build_memory_rebuild_lookup_service(
    database_url: &str,
) -> Result<Arc<dyn MemoryRebuildLookupPort>, MemoryRebuildLookupError> {
    let pool = sqlx::postgres::PgPoolOptions::new().connect_lazy(database_url)?;
    Ok(Arc::new(SqlxMemoryRebuildLookupService::new(pool)))
}

#[cfg(test)]
mod tests {
    use super::memory_rebuild_status_lookup_query;

    #[test]
    fn status_lookup_scopes_job_to_character_payload() {
        let query = memory_rebuild_status_lookup_query();

        assert!(query.contains("id = $1"));
        assert!(query.contains("user_id = $2"));
        assert!(query.contains("payload->>'character_id' = $3"));
    }
}
