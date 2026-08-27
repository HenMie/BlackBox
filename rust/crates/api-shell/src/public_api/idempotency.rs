use axum::http::{HeaderMap, StatusCode};
use serde::Serialize;
use serde_json::Value;
use sha2::{Digest, Sha256};
use sqlx::{Postgres, Row, Transaction};
use uuid::Uuid;

use super::error::ApiError;

const IDEMPOTENCY_HEADER: &str = "idempotency-key";

#[derive(Debug)]
pub enum Claim {
    New,
    Replay { status: StatusCode, body: Value },
}

pub fn required_key(headers: &HeaderMap) -> Result<String, ApiError> {
    let value = headers
        .get(IDEMPOTENCY_HEADER)
        .ok_or_else(|| ApiError::bad_request("Idempotency-Key header is required"))?
        .to_str()
        .map_err(|_| ApiError::bad_request("Idempotency-Key must be valid ASCII"))?;
    if value.is_empty() || value != value.trim() || value.len() > 255 {
        return Err(ApiError::bad_request(
            "Idempotency-Key must contain 1 to 255 characters without surrounding whitespace",
        ));
    }
    Ok(value.to_string())
}

pub fn request_hash<T: Serialize>(request: &T) -> Result<String, ApiError> {
    let encoded = serde_json::to_vec(request)
        .map_err(|_| ApiError::internal("Failed to hash idempotent request"))?;
    Ok(format!("{:x}", Sha256::digest(encoded)))
}

pub async fn claim(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    operation: &str,
    key: &str,
    hash: &str,
) -> Result<Claim, ApiError> {
    sqlx::query(
        "DELETE FROM idempotency_records
         WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3 AND expires_at <= NOW()",
    )
    .bind(user_id)
    .bind(operation)
    .bind(key)
    .execute(tx.as_mut())
    .await?;

    let inserted = sqlx::query(
        "INSERT INTO idempotency_records
         (user_id, operation, idempotency_key, request_hash)
         VALUES ($1, $2, $3, $4)
         ON CONFLICT DO NOTHING",
    )
    .bind(user_id)
    .bind(operation)
    .bind(key)
    .bind(hash)
    .execute(tx.as_mut())
    .await?;
    if inserted.rows_affected() == 1 {
        return Ok(Claim::New);
    }

    let row = sqlx::query(
        "SELECT request_hash, status, response_status, response_body
         FROM idempotency_records
         WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3
         FOR UPDATE",
    )
    .bind(user_id)
    .bind(operation)
    .bind(key)
    .fetch_one(tx.as_mut())
    .await?;
    let stored_hash: String = row.get("request_hash");
    if stored_hash.trim_end() != hash {
        return Err(ApiError::conflict(
            "Idempotency-Key was already used with a different request",
        ));
    }
    let status: String = row.get("status");
    if status != "completed" {
        return Err(ApiError::conflict(
            "The idempotent request is still in progress",
        ));
    }
    let response_status: i32 = row.get("response_status");
    let status = u16::try_from(response_status)
        .ok()
        .and_then(|value| StatusCode::from_u16(value).ok())
        .ok_or_else(|| ApiError::internal("Stored idempotent response status is invalid"))?;
    Ok(Claim::Replay {
        status,
        body: row.get("response_body"),
    })
}

pub async fn complete<T: Serialize>(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    operation: &str,
    key: &str,
    status: StatusCode,
    response: &T,
) -> Result<(), ApiError> {
    let body = serde_json::to_value(response)
        .map_err(|_| ApiError::internal("Failed to persist idempotent response"))?;
    let updated = sqlx::query(
        "UPDATE idempotency_records
         SET status = 'completed', response_status = $4, response_body = $5,
             completed_at = NOW()
         WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3
           AND status = 'in_progress'",
    )
    .bind(user_id)
    .bind(operation)
    .bind(key)
    .bind(i32::from(status.as_u16()))
    .bind(body)
    .execute(tx.as_mut())
    .await?;
    if updated.rows_affected() != 1 {
        return Err(ApiError::internal(
            "Idempotent response record could not be completed",
        ));
    }
    Ok(())
}

pub async fn abandon(
    tx: &mut Transaction<'_, Postgres>,
    user_id: Uuid,
    operation: &str,
    key: &str,
) -> Result<(), ApiError> {
    sqlx::query(
        "DELETE FROM idempotency_records
         WHERE user_id = $1 AND operation = $2 AND idempotency_key = $3
           AND status = 'in_progress'",
    )
    .bind(user_id)
    .bind(operation)
    .bind(key)
    .execute(tx.as_mut())
    .await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn request_hash_is_stable_and_body_sensitive() {
        assert_eq!(
            request_hash(&serde_json::json!({"a": 1})).unwrap(),
            request_hash(&serde_json::json!({"a": 1})).unwrap()
        );
        assert_ne!(
            request_hash(&serde_json::json!({"a": 1})).unwrap(),
            request_hash(&serde_json::json!({"a": 2})).unwrap()
        );
    }
}
