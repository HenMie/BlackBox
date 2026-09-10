use std::collections::HashSet;

use axum::{Json, extract::Query, extract::State};
use chrono::{DateTime, Days, NaiveDate, NaiveTime, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::app::AppState;

const DEFAULT_LIMIT: u32 = 100;
const MAX_LIMIT: u32 = 500;

#[derive(Debug, Deserialize, Default)]
pub struct TokenHistoryQuery {
    pub from_date: Option<String>,
    pub to_date: Option<String>,
    pub task_type: Option<String>,
    pub limit: Option<u32>,
    pub offset: Option<u32>,
}

#[derive(Debug, Deserialize, Default)]
pub struct TokenSummaryQuery {
    pub from_date: Option<String>,
    pub to_date: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct TokenAggregateQuery {
    pub target_date: Option<String>,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct TokenUsageEntry {
    pub id: Uuid,
    pub conversation_id: Option<Uuid>,
    pub provider: String,
    pub model: String,
    pub task_type: String,
    pub prompt_tokens: i32,
    pub cache_write_prompt_tokens: i32,
    pub cache_read_prompt_tokens: i32,
    pub completion_tokens: i32,
    pub total_tokens: i32,
    pub estimated_cost: f64,
    pub effective_config: serde_json::Value,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct TokenUsageSummary {
    pub date: String,
    pub task_type: String,
    pub prompt_tokens: i64,
    pub cache_write_prompt_tokens: i64,
    pub cache_read_prompt_tokens: i64,
    pub completion_tokens: i64,
    pub total_tokens: i64,
    pub estimated_cost: f64,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct AggregateResult {
    pub rows_aggregated: i64,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn parse_date_param(name: &str, value: Option<&str>) -> Result<Option<NaiveDate>, ApiError> {
    value
        .map(|raw| {
            NaiveDate::parse_from_str(raw, "%Y-%m-%d").map_err(|_| {
                ApiError::unprocessable(format!("{name} must be a valid YYYY-MM-DD date"))
            })
        })
        .transpose()
}

fn day_start(date: NaiveDate) -> DateTime<Utc> {
    DateTime::from_naive_utc_and_offset(date.and_time(NaiveTime::MIN), Utc)
}

fn day_end_exclusive(date: NaiveDate) -> Result<DateTime<Utc>, ApiError> {
    let next = date
        .checked_add_days(Days::new(1))
        .ok_or_else(|| ApiError::unprocessable("to_date is out of supported range"))?;
    Ok(day_start(next))
}

fn validate_limit(limit: Option<u32>) -> Result<u32, ApiError> {
    let limit = limit.unwrap_or(DEFAULT_LIMIT);
    if !(1..=MAX_LIMIT).contains(&limit) {
        return Err(ApiError::unprocessable("limit must be between 1 and 500"));
    }
    Ok(limit)
}

#[utoipa::path(
    get,
    path = "/api/v1/usage/tokens/history",
    tag = "usage",
    params(
        ("from_date" = Option<String>, Query, description = "Start date (YYYY-MM-DD, inclusive)"),
        ("to_date" = Option<String>, Query, description = "End date (YYYY-MM-DD, inclusive)"),
        ("task_type" = Option<String>, Query, description = "Filter by task type (e.g. main_chat, diary, moment)"),
        ("limit" = Option<u32>, Query, description = "Page size, 1-500 (default 100)"),
        ("offset" = Option<u32>, Query, description = "Offset pagination: rows to skip (default 0); this endpoint does not use cursor pagination"),
    ),
    responses(
        (status = 200, description = "Token usage ledger entries, newest first", body = [TokenUsageEntry]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Invalid date or limit", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn token_history(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<TokenHistoryQuery>,
) -> Result<Json<Vec<TokenUsageEntry>>, ApiError> {
    let from_date = parse_date_param("from_date", query.from_date.as_deref())?;
    let to_date = parse_date_param("to_date", query.to_date.as_deref())?;
    let limit = validate_limit(query.limit)?;
    let offset = query.offset.unwrap_or(0);
    let pool = db_pool(&state)?;

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT id, conversation_id, provider, model, task_type, prompt_tokens, \
         cache_write_prompt_tokens, cache_read_prompt_tokens, completion_tokens, \
         total_tokens, estimated_cost, effective_config, created_at \
         FROM token_usage_ledger WHERE user_id = ",
    );
    builder.push_bind(user.id);

    if let Some(from_date) = from_date {
        builder
            .push(" AND created_at >= ")
            .push_bind(day_start(from_date));
    }
    if let Some(to_date) = to_date {
        builder
            .push(" AND created_at < ")
            .push_bind(day_end_exclusive(to_date)?);
    }
    if let Some(task_type) = query.task_type.filter(|value| !value.is_empty()) {
        builder.push(" AND task_type = ").push_bind(task_type);
    }
    builder
        .push(" ORDER BY created_at DESC OFFSET ")
        .push_bind(i64::from(offset))
        .push(" LIMIT ")
        .push_bind(i64::from(limit));

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load token usage history"))?;

    Ok(Json(
        rows.into_iter()
            .map(|row| TokenUsageEntry {
                id: row.get("id"),
                conversation_id: row.get("conversation_id"),
                provider: row.get("provider"),
                model: row.get("model"),
                task_type: row.get("task_type"),
                prompt_tokens: row.get("prompt_tokens"),
                cache_write_prompt_tokens: row.get("cache_write_prompt_tokens"),
                cache_read_prompt_tokens: row.get("cache_read_prompt_tokens"),
                completion_tokens: row.get("completion_tokens"),
                total_tokens: row.get("total_tokens"),
                estimated_cost: row.get("estimated_cost"),
                effective_config: row.get("effective_config"),
                created_at: row.get("created_at"),
            })
            .collect(),
    ))
}

#[utoipa::path(
    get,
    path = "/api/v1/usage/tokens/summary",
    tag = "usage",
    params(
        ("from_date" = Option<String>, Query, description = "Start date (YYYY-MM-DD, inclusive)"),
        ("to_date" = Option<String>, Query, description = "End date (YYYY-MM-DD, inclusive)"),
    ),
    responses(
        (status = 200, description = "Per-day per-task-type token usage rollup, newest first; combines the daily aggregate table with not-yet-aggregated ledger rows", body = [TokenUsageSummary]),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Invalid date", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn token_summary(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<TokenSummaryQuery>,
) -> Result<Json<Vec<TokenUsageSummary>>, ApiError> {
    let from_date = parse_date_param("from_date", query.from_date.as_deref())?;
    let to_date = parse_date_param("to_date", query.to_date.as_deref())?;
    let pool = db_pool(&state)?;

    let mut daily_builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT usage_date, task_type, total_prompt_tokens, \
         total_cache_write_prompt_tokens, total_cache_read_prompt_tokens, \
         total_completion_tokens, total_tokens, total_cost \
         FROM token_usage_daily WHERE user_id = ",
    );
    daily_builder.push_bind(user.id);
    if let Some(from_date) = from_date {
        daily_builder
            .push(" AND usage_date >= ")
            .push_bind(from_date);
    }
    if let Some(to_date) = to_date {
        daily_builder.push(" AND usage_date <= ").push_bind(to_date);
    }
    daily_builder.push(" ORDER BY usage_date DESC");

    let daily_rows = daily_builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load token usage summary"))?;

    let mut covered_dates = HashSet::new();
    let mut summaries: Vec<TokenUsageSummary> = Vec::new();
    for row in daily_rows {
        let usage_date: NaiveDate = row.get("usage_date");
        covered_dates.insert(usage_date);
        summaries.push(TokenUsageSummary {
            date: usage_date.to_string(),
            task_type: row.get("task_type"),
            prompt_tokens: row.get("total_prompt_tokens"),
            cache_write_prompt_tokens: row.get("total_cache_write_prompt_tokens"),
            cache_read_prompt_tokens: row.get("total_cache_read_prompt_tokens"),
            completion_tokens: row.get("total_completion_tokens"),
            total_tokens: row.get("total_tokens"),
            estimated_cost: row.get("total_cost"),
        });
    }

    let ledger_rows = aggregate_ledger_rows(pool, user.id, from_date, to_date).await?;
    for row in ledger_rows {
        let usage_date: NaiveDate = row.get("usage_date");
        if covered_dates.contains(&usage_date) {
            continue;
        }
        summaries.push(TokenUsageSummary {
            date: usage_date.to_string(),
            task_type: row.get("task_type"),
            prompt_tokens: row
                .try_get::<Option<i64>, _>("prompt_tokens")
                .ok()
                .flatten()
                .unwrap_or(0),
            cache_write_prompt_tokens: row
                .try_get::<Option<i64>, _>("cache_write_prompt_tokens")
                .ok()
                .flatten()
                .unwrap_or(0),
            cache_read_prompt_tokens: row
                .try_get::<Option<i64>, _>("cache_read_prompt_tokens")
                .ok()
                .flatten()
                .unwrap_or(0),
            completion_tokens: row
                .try_get::<Option<i64>, _>("completion_tokens")
                .ok()
                .flatten()
                .unwrap_or(0),
            total_tokens: row
                .try_get::<Option<i64>, _>("total_tokens")
                .ok()
                .flatten()
                .unwrap_or(0),
            estimated_cost: row
                .try_get::<Option<f64>, _>("estimated_cost")
                .ok()
                .flatten()
                .unwrap_or(0.0),
        });
    }

    summaries.sort_by(|left, right| right.date.cmp(&left.date));
    Ok(Json(summaries))
}

async fn aggregate_ledger_rows(
    pool: &PgPool,
    user_id: Uuid,
    from_date: Option<NaiveDate>,
    to_date: Option<NaiveDate>,
) -> Result<Vec<sqlx::postgres::PgRow>, ApiError> {
    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(
        "SELECT DATE(created_at) AS usage_date, task_type, \
         SUM(prompt_tokens)::BIGINT AS prompt_tokens, \
         SUM(cache_write_prompt_tokens)::BIGINT AS cache_write_prompt_tokens, \
         SUM(cache_read_prompt_tokens)::BIGINT AS cache_read_prompt_tokens, \
         SUM(completion_tokens)::BIGINT AS completion_tokens, \
         SUM(total_tokens)::BIGINT AS total_tokens, \
         SUM(estimated_cost)::DOUBLE PRECISION AS estimated_cost \
         FROM token_usage_ledger WHERE user_id = ",
    );
    builder.push_bind(user_id);
    if let Some(from_date) = from_date {
        builder
            .push(" AND created_at >= ")
            .push_bind(day_start(from_date));
    }
    if let Some(to_date) = to_date {
        builder
            .push(" AND created_at < ")
            .push_bind(day_end_exclusive(to_date)?);
    }
    builder.push(" GROUP BY usage_date, task_type ORDER BY usage_date DESC");
    builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to aggregate token usage ledger"))
}

#[utoipa::path(
    post,
    path = "/api/v1/usage/tokens/aggregate",
    tag = "usage",
    params(
        ("target_date" = Option<String>, Query, description = "Date to aggregate (YYYY-MM-DD); defaults to yesterday (UTC)"),
    ),
    responses(
        (status = 200, description = "Ledger rows aggregated into the daily rollup for the current user", body = AggregateResult),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Invalid target_date", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn trigger_aggregate(
    State(state): State<AppState>,
    user: AuthUser,
    Query(query): Query<TokenAggregateQuery>,
) -> Result<Json<AggregateResult>, ApiError> {
    let target_date = match query.target_date.as_deref() {
        Some(raw) => parse_date_param("target_date", Some(raw))?.expect("date was provided"),
        None => Utc::now()
            .date_naive()
            .checked_sub_days(Days::new(1))
            .ok_or_else(|| ApiError::internal("Failed to resolve default aggregate date"))?,
    };
    let pool = db_pool(&state)?;
    let rows_aggregated = aggregate_daily_for_user(pool, user.id, target_date).await?;
    Ok(Json(AggregateResult { rows_aggregated }))
}

async fn aggregate_daily_for_user(
    pool: &PgPool,
    user_id: Uuid,
    target_date: NaiveDate,
) -> Result<i64, ApiError> {
    let start = day_start(target_date);
    let end = day_end_exclusive(target_date)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to aggregate token usage"))?;

    let rows = sqlx::query(
        "SELECT user_id, DATE(created_at) AS usage_date, task_type, \
         SUM(prompt_tokens)::BIGINT AS prompt_tokens, \
         SUM(cache_write_prompt_tokens)::BIGINT AS cache_write_prompt_tokens, \
         SUM(cache_read_prompt_tokens)::BIGINT AS cache_read_prompt_tokens, \
         SUM(completion_tokens)::BIGINT AS completion_tokens, \
         SUM(total_tokens)::BIGINT AS total_tokens, \
         SUM(estimated_cost)::DOUBLE PRECISION AS estimated_cost \
         FROM token_usage_ledger \
         WHERE user_id = $1 AND created_at >= $2 AND created_at < $3 \
         GROUP BY user_id, usage_date, task_type",
    )
    .bind(user_id)
    .bind(start)
    .bind(end)
    .fetch_all(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to aggregate token usage"))?;

    let mut count = 0_i64;
    for row in rows {
        let task_type: String = row.get("task_type");
        let prompt_tokens = row
            .try_get::<Option<i64>, _>("prompt_tokens")
            .ok()
            .flatten()
            .unwrap_or(0);
        let cache_write_prompt_tokens = row
            .try_get::<Option<i64>, _>("cache_write_prompt_tokens")
            .ok()
            .flatten()
            .unwrap_or(0);
        let cache_read_prompt_tokens = row
            .try_get::<Option<i64>, _>("cache_read_prompt_tokens")
            .ok()
            .flatten()
            .unwrap_or(0);
        let completion_tokens = row
            .try_get::<Option<i64>, _>("completion_tokens")
            .ok()
            .flatten()
            .unwrap_or(0);
        let total_tokens = row
            .try_get::<Option<i64>, _>("total_tokens")
            .ok()
            .flatten()
            .unwrap_or(0);
        let estimated_cost = row
            .try_get::<Option<f64>, _>("estimated_cost")
            .ok()
            .flatten()
            .unwrap_or(0.0);

        let existing = sqlx::query("SELECT id FROM token_usage_daily WHERE user_id = $1 AND usage_date = $2 AND task_type = $3 LIMIT 1")
            .bind(user_id)
            .bind(target_date)
            .bind(&task_type)
            .fetch_optional(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to aggregate token usage"))?;

        if let Some(existing) = existing {
            let id: Uuid = existing.get("id");
            sqlx::query(
                "UPDATE token_usage_daily SET \
                 total_prompt_tokens = $1, total_cache_write_prompt_tokens = $2, \
                 total_cache_read_prompt_tokens = $3, total_completion_tokens = $4, \
                 total_tokens = $5, total_cost = $6, updated_at = NOW() WHERE id = $7",
            )
            .bind(prompt_tokens)
            .bind(cache_write_prompt_tokens)
            .bind(cache_read_prompt_tokens)
            .bind(completion_tokens)
            .bind(total_tokens)
            .bind(estimated_cost)
            .bind(id)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to aggregate token usage"))?;
        } else {
            sqlx::query(
                "INSERT INTO token_usage_daily \
                 (id, user_id, usage_date, task_type, total_prompt_tokens, \
                  total_cache_write_prompt_tokens, total_cache_read_prompt_tokens, \
                  total_completion_tokens, total_tokens, total_cost) \
                 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)",
            )
            .bind(Uuid::new_v4())
            .bind(user_id)
            .bind(target_date)
            .bind(&task_type)
            .bind(prompt_tokens)
            .bind(cache_write_prompt_tokens)
            .bind(cache_read_prompt_tokens)
            .bind(completion_tokens)
            .bind(total_tokens)
            .bind(estimated_cost)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to aggregate token usage"))?;
        }
        count += 1;
    }

    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to aggregate token usage"))?;
    Ok(count)
}

#[cfg(test)]
mod tests {
    use axum::{Json, extract::Query, extract::State, http::StatusCode};
    use chrono::Utc;
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        TokenAggregateQuery, TokenHistoryQuery, TokenSummaryQuery, token_history, token_summary,
        trigger_aggregate,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000222").expect("uuid should parse"),
            email: "tokens@example.com".to_string(),
            username: "tokens".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[tokio::test]
    async fn token_history_rejects_zero_limit_before_db_pool() {
        let err = token_history(
            State(AppState::test_stub()),
            sample_user(),
            Query(TokenHistoryQuery {
                limit: Some(0),
                ..TokenHistoryQuery::default()
            }),
        )
        .await
        .expect_err("invalid limit should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "limit must be between 1 and 500");
    }

    #[tokio::test]
    async fn token_summary_rejects_bad_date_before_db_pool() {
        let err = token_summary(
            State(AppState::test_stub()),
            sample_user(),
            Query(TokenSummaryQuery {
                from_date: Some("not-a-date".to_string()),
                to_date: None,
            }),
        )
        .await
        .expect_err("invalid date should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "from_date must be a valid YYYY-MM-DD date");
    }

    #[tokio::test]
    async fn token_history_valid_request_reaches_db_pool_boundary() {
        let err = token_history(
            State(AppState::test_stub()),
            sample_user(),
            Query(TokenHistoryQuery {
                from_date: Some("2026-02-01".to_string()),
                to_date: Some("2026-02-28".to_string()),
                task_type: Some("main_chat".to_string()),
                limit: Some(25),
                offset: Some(10),
            }),
        )
        .await
        .expect_err("valid history request should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn token_summary_valid_request_reaches_db_pool_boundary() {
        let err = token_summary(
            State(AppState::test_stub()),
            sample_user(),
            Query(TokenSummaryQuery {
                from_date: Some("2026-02-01".to_string()),
                to_date: Some("2026-02-28".to_string()),
            }),
        )
        .await
        .expect_err("valid summary request should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn trigger_aggregate_valid_payload_requires_db_pool() {
        let err = trigger_aggregate(
            State(AppState::test_stub()),
            sample_user(),
            Query(TokenAggregateQuery {
                target_date: Some("2026-02-01".to_string()),
            }),
        )
        .await
        .expect_err("valid aggregate request should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn token_usage_response_shapes_match_public_contract() {
        let entry = super::TokenUsageEntry {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000333").expect("uuid should parse"),
            conversation_id: None,
            provider: "openai".to_string(),
            model: "gpt-5.6-terra".to_string(),
            task_type: "main_chat".to_string(),
            prompt_tokens: 12,
            cache_write_prompt_tokens: 1,
            cache_read_prompt_tokens: 2,
            completion_tokens: 6,
            total_tokens: 21,
            estimated_cost: 0.0042,
            effective_config: serde_json::json!({}),
            created_at: Utc::now(),
        };
        let body = serde_json::to_value(Json(vec![entry]).0).expect("entry serializes");
        assert_eq!(body[0]["provider"], "openai");
        assert_eq!(body[0]["cache_write_prompt_tokens"], 1);

        let summary = super::TokenUsageSummary {
            date: "2026-02-01".to_string(),
            task_type: "main_chat".to_string(),
            prompt_tokens: 12,
            cache_write_prompt_tokens: 1,
            cache_read_prompt_tokens: 2,
            completion_tokens: 6,
            total_tokens: 21,
            estimated_cost: 0.0042,
        };
        let body = serde_json::to_value(summary).expect("summary serializes");
        assert_eq!(body["date"], "2026-02-01");
        assert_eq!(body["total_tokens"], 21);
    }
}
