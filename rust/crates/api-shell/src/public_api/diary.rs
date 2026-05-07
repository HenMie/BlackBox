use axum::{
    Json,
    extract::{Query, State},
};
use chrono::{DateTime, Datelike, NaiveDate, Utc};
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

#[derive(Debug, Deserialize)]
pub struct DiaryByDateQuery {
    pub character_id: Uuid,
    #[serde(rename = "date")]
    pub entry_date: NaiveDate,
}

#[derive(Debug, Deserialize)]
pub struct DiaryListQuery {
    pub character_id: Uuid,
    #[serde(rename = "from")]
    pub from_date: NaiveDate,
    #[serde(rename = "to")]
    pub to_date: NaiveDate,
}

#[derive(Debug, Deserialize)]
pub struct DiaryDatesQuery {
    pub character_id: Uuid,
    pub year: i32,
    pub month: u32,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct DiaryEntryResponse {
    pub id: Uuid,
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub entry_date: NaiveDate,
    pub content: String,
    pub scope: String,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct DiaryListResponse {
    pub entries: Vec<DiaryEntryResponse>,
    pub total: usize,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct DiaryDateListResponse {
    pub dates: Vec<NaiveDate>,
}

#[derive(Debug, Clone)]
struct DiaryEntryRow {
    id: Uuid,
    user_id: Uuid,
    character_id: Uuid,
    entry_date: NaiveDate,
    content: String,
    scope: String,
    created_at: DateTime<Utc>,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn validate_diary_list_range(from_date: NaiveDate, to_date: NaiveDate) -> Result<(), ApiError> {
    if from_date > to_date {
        return Err(ApiError::bad_request("'from' must be <= 'to'"));
    }
    Ok(())
}

fn validate_diary_month(year: i32, month: u32) -> Result<(), ApiError> {
    if !(1900..=2100).contains(&year) {
        return Err(ApiError::unprocessable(
            "year must be between 1900 and 2100",
        ));
    }
    if !(1..=12).contains(&month) {
        return Err(ApiError::unprocessable("month must be between 1 and 12"));
    }
    Ok(())
}

fn last_day_of_month(year: i32, month: u32) -> Result<u32, ApiError> {
    validate_diary_month(year, month)?;
    let (next_year, next_month) = if month == 12 {
        (year + 1, 1)
    } else {
        (year, month + 1)
    };
    let next_month_start = NaiveDate::from_ymd_opt(next_year, next_month, 1)
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?;
    Ok(next_month_start
        .pred_opt()
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?
        .day())
}

fn row_to_diary_entry(row: sqlx::postgres::PgRow) -> DiaryEntryRow {
    DiaryEntryRow {
        id: row.get("id"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        entry_date: row.get("entry_date"),
        content: row.get("content"),
        scope: row.get("scope"),
        created_at: row.get("created_at"),
    }
}

fn response_from_entry(row: DiaryEntryRow) -> DiaryEntryResponse {
    DiaryEntryResponse {
        id: row.id,
        user_id: row.user_id,
        character_id: row.character_id,
        entry_date: row.entry_date,
        content: row.content,
        scope: row.scope,
        created_at: row.created_at,
    }
}

fn diary_entry_by_date_query() -> &'static str {
    "SELECT id, user_id, character_id, entry_date, content, scope, created_at \
     FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date = $3 LIMIT 1"
}

fn diary_entries_range_query() -> &'static str {
    "SELECT id, user_id, character_id, entry_date, content, scope, created_at \
     FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date >= $3 AND entry_date <= $4 \
     ORDER BY entry_date DESC"
}

fn diary_dates_query() -> &'static str {
    "SELECT entry_date FROM ai_diary_entries \
     WHERE user_id = $1 AND character_id = $2 AND entry_date >= $3 AND entry_date <= $4 \
     ORDER BY entry_date"
}

pub async fn get_diary_by_date(
    Query(query): Query<DiaryByDateQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryEntryResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(diary_entry_by_date_query())
        .bind(user.id)
        .bind(query.character_id)
        .bind(query.entry_date)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load diary entry"))?
        .ok_or_else(|| ApiError::not_found("No diary entry for this date"))?;

    Ok(Json(response_from_entry(row_to_diary_entry(row))))
}

pub async fn list_diary_entries(
    Query(query): Query<DiaryListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryListResponse>, ApiError> {
    validate_diary_list_range(query.from_date, query.to_date)?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(diary_entries_range_query())
        .bind(user.id)
        .bind(query.character_id)
        .bind(query.from_date)
        .bind(query.to_date)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list diary entries"))?;
    let entries: Vec<DiaryEntryResponse> = rows
        .into_iter()
        .map(row_to_diary_entry)
        .map(response_from_entry)
        .collect();
    Ok(Json(DiaryListResponse {
        total: entries.len(),
        entries,
    }))
}

pub async fn list_diary_dates(
    Query(query): Query<DiaryDatesQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<DiaryDateListResponse>, ApiError> {
    let last_day = last_day_of_month(query.year, query.month)?;
    let first_day = NaiveDate::from_ymd_opt(query.year, query.month, 1)
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?;
    let last_day = NaiveDate::from_ymd_opt(query.year, query.month, last_day)
        .ok_or_else(|| ApiError::unprocessable("invalid year or month"))?;
    let pool = db_pool(&state)?;
    let rows = sqlx::query(diary_dates_query())
        .bind(user.id)
        .bind(query.character_id)
        .bind(first_day)
        .bind(last_day)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list diary dates"))?;
    let dates = rows.into_iter().map(|row| row.get("entry_date")).collect();
    Ok(Json(DiaryDateListResponse { dates }))
}

#[cfg(test)]
mod tests {
    use axum::{
        extract::{Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, NaiveDate, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        DiaryEntryRow, DiaryListQuery, diary_dates_query, diary_entries_range_query,
        diary_entry_by_date_query, get_diary_by_date, last_day_of_month, list_diary_dates,
        list_diary_entries, response_from_entry, validate_diary_list_range, validate_diary_month,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000911").expect("uuid should parse"),
            email: "diary@example.com".to_string(),
            username: "diary".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn sample_entry(entry_date: NaiveDate) -> DiaryEntryRow {
        DiaryEntryRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000912").expect("uuid should parse"),
            user_id: Uuid::parse_str("00000000-0000-0000-0000-000000000911")
                .expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                .expect("uuid should parse"),
            entry_date,
            content: "Today was a good day.".to_string(),
            scope: "diary".to_string(),
            created_at: DateTime::parse_from_rfc3339("2026-02-09T12:00:00Z")
                .expect("timestamp should parse")
                .with_timezone(&Utc),
        }
    }

    #[test]
    fn diary_public_handler_prep_serializes_python_entry_shape() {
        let date = NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date");
        let response = response_from_entry(sample_entry(date));
        assert_eq!(response.entry_date, date);
        assert_eq!(response.content, "Today was a good day.");
        assert_eq!(response.scope, "diary");
    }

    #[test]
    fn diary_public_handler_prep_keeps_python_range_error() {
        let from_date = NaiveDate::from_ymd_opt(2026, 2, 28).expect("valid date");
        let to_date = NaiveDate::from_ymd_opt(2026, 2, 1).expect("valid date");
        let err =
            validate_diary_list_range(from_date, to_date).expect_err("invalid range should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "'from' must be <= 'to'");
    }

    #[test]
    fn diary_public_handler_prep_calculates_month_end_like_python_monthrange() {
        assert_eq!(last_day_of_month(2026, 2).expect("valid month"), 28);
        assert_eq!(last_day_of_month(2024, 2).expect("leap month"), 29);
        assert_eq!(last_day_of_month(2026, 12).expect("december"), 31);
    }

    #[test]
    fn diary_public_handler_prep_rejects_invalid_month() {
        let err = validate_diary_month(2026, 13).expect_err("bad month should fail");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "month must be between 1 and 12");
    }

    #[tokio::test]
    async fn get_diary_by_date_valid_request_reaches_db_pool_boundary() {
        let err = get_diary_by_date(
            Query(super::DiaryByDateQuery {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                    .expect("uuid should parse"),
                entry_date: NaiveDate::from_ymd_opt(2026, 2, 9).expect("valid date"),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn diary_public_handler_prep_is_read_only_query_shape() {
        let by_date = diary_entry_by_date_query();
        let range = diary_entries_range_query();
        let dates = diary_dates_query();
        let joined = format!("{by_date} {range} {dates}");

        assert!(by_date.contains("FROM ai_diary_entries"));
        assert!(by_date.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(by_date.contains("entry_date = $3 LIMIT 1"));

        assert!(range.contains("FROM ai_diary_entries"));
        assert!(range.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(range.contains("entry_date >= $3 AND entry_date <= $4"));
        assert!(range.contains("ORDER BY entry_date DESC"));

        assert!(dates.contains("SELECT entry_date FROM ai_diary_entries"));
        assert!(dates.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(dates.contains("entry_date >= $3 AND entry_date <= $4"));
        assert!(dates.contains("ORDER BY entry_date"));
        assert!(!dates.contains("ORDER BY entry_date DESC"));

        assert!(!joined.contains("SELECT *"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[tokio::test]
    async fn list_diary_entries_valid_request_reaches_db_pool_boundary() {
        let err = list_diary_entries(
            Query(DiaryListQuery {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                    .expect("uuid should parse"),
                from_date: NaiveDate::from_ymd_opt(2026, 2, 1).expect("valid date"),
                to_date: NaiveDate::from_ymd_opt(2026, 2, 28).expect("valid date"),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_diary_dates_valid_request_reaches_db_pool_boundary() {
        let err = list_diary_dates(
            Query(super::DiaryDatesQuery {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000913")
                    .expect("uuid should parse"),
                year: 2026,
                month: 2,
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
