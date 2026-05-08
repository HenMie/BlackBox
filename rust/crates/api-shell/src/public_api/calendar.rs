use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use chrono::{DateTime, Datelike, NaiveDate, NaiveTime, Utc};
use serde::{Deserialize, Deserializer, Serialize};
use serde_json::{Map, Value, json};
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

#[derive(Debug, Deserialize)]
pub struct CalendarMonthQuery {
    pub year: i32,
    pub month: u32,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct CalendarItemResponse {
    #[serde(rename = "type")]
    pub item_type: String,
    pub code: String,
    pub title: String,
    pub date: NaiveDate,
    pub note: Option<String>,
    pub is_lunar: Option<bool>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct CalendarMonthResponse {
    pub year: i32,
    pub month: u32,
    pub items: Vec<CalendarItemResponse>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AnniversaryCreate {
    pub title: String,
    pub date: NaiveDate,
    pub note: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NullablePatchField<T> {
    Missing,
    Null,
    Value(T),
}

impl<T> Default for NullablePatchField<T> {
    fn default() -> Self {
        Self::Missing
    }
}

impl<'de, T> Deserialize<'de> for NullablePatchField<T>
where
    T: Deserialize<'de>,
{
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        Option::<T>::deserialize(deserializer).map(|value| match value {
            Some(value) => Self::Value(value),
            None => Self::Null,
        })
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AnniversaryUpdate {
    pub title: Option<String>,
    pub date: Option<NaiveDate>,
    #[serde(default)]
    pub note: NullablePatchField<String>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AnniversaryResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub title: String,
    pub date: Option<NaiveDate>,
    pub note: Option<String>,
}

#[derive(Debug, Clone)]
struct CalendarCharacterRow {
    festivals_enabled: bool,
}

#[derive(Debug, Clone)]
struct AnniversaryEventRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    title: String,
    event_date: Option<DateTime<Utc>>,
    description: Option<String>,
    content: Option<Value>,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn validate_calendar_month_query(query: &CalendarMonthQuery) -> Result<(), ApiError> {
    if !(1900..=2100).contains(&query.year) {
        return Err(ApiError::unprocessable(
            "year must be between 1900 and 2100",
        ));
    }
    if !(1..=12).contains(&query.month) {
        return Err(ApiError::unprocessable("month must be between 1 and 12"));
    }
    Ok(())
}

fn validate_anniversary_title(title: &str) -> Result<(), ApiError> {
    let len = title.chars().count();
    if len == 0 || len > 200 {
        return Err(ApiError::unprocessable(
            "title must be between 1 and 200 characters",
        ));
    }
    Ok(())
}

fn validate_anniversary_create(body: &AnniversaryCreate) -> Result<(), ApiError> {
    validate_anniversary_title(&body.title)
}

fn validate_anniversary_update(body: &AnniversaryUpdate) -> Result<(), ApiError> {
    if let Some(title) = body.title.as_deref() {
        validate_anniversary_title(title)?;
    }
    Ok(())
}

fn datetime_from_date(date: NaiveDate) -> DateTime<Utc> {
    DateTime::from_naive_utc_and_offset(date.and_time(NaiveTime::MIN), Utc)
}

fn is_anniversary_content(content: Option<&Value>) -> bool {
    content
        .and_then(Value::as_object)
        .and_then(|payload| payload.get("kind"))
        .and_then(Value::as_str)
        == Some("anniversary")
}

fn anniversary_date_from_event(event: &AnniversaryEventRow) -> Option<NaiveDate> {
    if let Some(event_date) = event.event_date {
        return Some(event_date.date_naive());
    }

    event
        .content
        .as_ref()
        .and_then(Value::as_object)
        .and_then(|payload| payload.get("date"))
        .and_then(Value::as_str)
        .and_then(|date| NaiveDate::parse_from_str(date, "%Y-%m-%d").ok())
}

fn resolve_anniversary_occurrence_date(
    source_date: NaiveDate,
    target_year: i32,
) -> Option<NaiveDate> {
    NaiveDate::from_ymd_opt(target_year, source_date.month(), source_date.day()).or_else(|| {
        if source_date.month() == 2 && source_date.day() == 29 {
            NaiveDate::from_ymd_opt(target_year, 2, 28)
        } else {
            None
        }
    })
}

fn anniversary_note_from_event(event: &AnniversaryEventRow) -> Option<String> {
    event
        .content
        .as_ref()
        .and_then(Value::as_object)
        .and_then(|payload| payload.get("note"))
        .and_then(Value::as_str)
        .map(ToOwned::to_owned)
        .or_else(|| event.description.clone())
}

fn row_to_anniversary_event(row: sqlx::postgres::PgRow) -> AnniversaryEventRow {
    AnniversaryEventRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        title: row.get("title"),
        event_date: row.get("event_date"),
        description: row.get("description"),
        content: row.get("content"),
    }
}

fn response_from_event(event: &AnniversaryEventRow) -> AnniversaryResponse {
    AnniversaryResponse {
        id: event.id,
        created_at: event.created_at,
        updated_at: event.updated_at,
        title: event.title.clone(),
        date: anniversary_date_from_event(event),
        note: event.description.clone(),
    }
}

fn calendar_items_from_anniversaries(
    events: &[AnniversaryEventRow],
    year: i32,
    month: u32,
) -> Vec<CalendarItemResponse> {
    let mut items = Vec::new();
    for event in events {
        if !is_anniversary_content(event.content.as_ref()) {
            continue;
        }
        let Some(event_date) = anniversary_date_from_event(event) else {
            continue;
        };
        if event_date.month() != month {
            continue;
        }
        let Some(occurrence_date) = resolve_anniversary_occurrence_date(event_date, year) else {
            continue;
        };
        items.push(CalendarItemResponse {
            item_type: "anniversary".to_string(),
            code: format!("anniversary:{}", event.id),
            title: event.title.clone(),
            date: occurrence_date,
            note: anniversary_note_from_event(event),
            is_lunar: None,
        });
    }
    items.sort_by(|left, right| {
        left.date
            .cmp(&right.date)
            .then_with(|| left.item_type.cmp(&right.item_type))
            .then_with(|| left.title.cmp(&right.title))
    });
    items
}

fn unsupported_festival_owner_error() -> ApiError {
    ApiError {
        status: StatusCode::NOT_IMPLEMENTED,
        detail: "festival calculation remains Python-owned for /api/v1/calendar".to_string(),
    }
}

async fn get_owned_character_row(
    pool: &PgPool,
    character_id: Uuid,
    user_id: Uuid,
) -> Result<CalendarCharacterRow, ApiError> {
    let row = sqlx::query(
        "SELECT festivals_enabled FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(character_id)
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load calendar character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    Ok(CalendarCharacterRow {
        festivals_enabled: row.get("festivals_enabled"),
    })
}

async fn load_anniversary_events(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<Vec<AnniversaryEventRow>, ApiError> {
    let rows = sqlx::query(
        "SELECT id, created_at, updated_at, title, event_date, description, content \
         FROM memory_events WHERE user_id = $1 AND character_id = $2 \
         ORDER BY event_date ASC NULLS LAST, created_at ASC",
    )
    .bind(user_id)
    .bind(character_id)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load calendar anniversaries"))?;

    Ok(rows.into_iter().map(row_to_anniversary_event).collect())
}

async fn get_user_anniversary_event(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    event_id: Uuid,
) -> Result<AnniversaryEventRow, ApiError> {
    let row = sqlx::query(
        "SELECT id, created_at, updated_at, title, event_date, description, content \
         FROM memory_events WHERE id = $1 AND user_id = $2 AND character_id = $3 LIMIT 1",
    )
    .bind(event_id)
    .bind(user_id)
    .bind(character_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load anniversary"))?
    .ok_or_else(|| ApiError::not_found("Anniversary not found"))?;

    let event = row_to_anniversary_event(row);
    if !is_anniversary_content(event.content.as_ref()) {
        return Err(ApiError::not_found("Anniversary not found"));
    }
    Ok(event)
}

fn next_content_with_update(
    existing_content: Option<Value>,
    date: Option<NaiveDate>,
    note: NullablePatchField<String>,
) -> Value {
    let mut payload = match existing_content {
        Some(Value::Object(payload)) => payload,
        _ => Map::new(),
    };
    payload.insert("kind".to_string(), Value::String("anniversary".to_string()));
    if let Some(date) = date {
        payload.insert("date".to_string(), Value::String(date.to_string()));
    }
    match note {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            payload.insert("note".to_string(), Value::Null);
        }
        NullablePatchField::Value(note) => {
            payload.insert("note".to_string(), Value::String(note));
        }
    }
    Value::Object(payload)
}

pub async fn get_calendar_month(
    Path(character_id): Path<Uuid>,
    Query(query): Query<CalendarMonthQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<CalendarMonthResponse>, ApiError> {
    validate_calendar_month_query(&query)?;
    let pool = db_pool(&state)?;
    let character = get_owned_character_row(pool, character_id, user.id).await?;
    if character.festivals_enabled {
        return Err(unsupported_festival_owner_error());
    }

    let anniversaries = load_anniversary_events(pool, user.id, character_id).await?;
    Ok(Json(CalendarMonthResponse {
        year: query.year,
        month: query.month,
        items: calendar_items_from_anniversaries(&anniversaries, query.year, query.month),
    }))
}

pub async fn create_anniversary(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<AnniversaryCreate>,
) -> Result<(StatusCode, Json<AnniversaryResponse>), ApiError> {
    validate_anniversary_create(&body)?;
    let pool = db_pool(&state)?;
    get_owned_character_row(pool, character_id, user.id).await?;

    let row = sqlx::query(
        "INSERT INTO memory_events \
         (id, user_id, character_id, title, event_date, description, content, version) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, 1) \
         RETURNING id, created_at, updated_at, title, event_date, description, content",
    )
    .bind(Uuid::new_v4())
    .bind(user.id)
    .bind(character_id)
    .bind(&body.title)
    .bind(datetime_from_date(body.date))
    .bind(&body.note)
    .bind(json!({
        "kind": "anniversary",
        "date": body.date.to_string(),
        "note": body.note,
    }))
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to create anniversary"))?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_event(&row_to_anniversary_event(row))),
    ))
}

pub async fn update_anniversary(
    Path((character_id, event_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<AnniversaryUpdate>,
) -> Result<Json<AnniversaryResponse>, ApiError> {
    validate_anniversary_update(&body)?;
    let pool = db_pool(&state)?;
    get_owned_character_row(pool, character_id, user.id).await?;
    let existing = get_user_anniversary_event(pool, user.id, character_id, event_id).await?;

    let next_title = body.title.unwrap_or_else(|| existing.title.clone());
    let next_event_date = body.date.map(datetime_from_date).or(existing.event_date);
    let next_description = match body.note.clone() {
        NullablePatchField::Missing => existing.description.clone(),
        NullablePatchField::Null => None,
        NullablePatchField::Value(note) => Some(note),
    };
    let next_content = next_content_with_update(existing.content, body.date, body.note);

    let row = sqlx::query(
        "UPDATE memory_events SET title = $1, event_date = $2, description = $3, content = $4, updated_at = NOW() \
         WHERE id = $5 AND user_id = $6 AND character_id = $7 \
         RETURNING id, created_at, updated_at, title, event_date, description, content",
    )
    .bind(next_title)
    .bind(next_event_date)
    .bind(next_description)
    .bind(next_content)
    .bind(event_id)
    .bind(user.id)
    .bind(character_id)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to update anniversary"))?;

    Ok(Json(response_from_event(&row_to_anniversary_event(row))))
}

pub async fn delete_anniversary(
    Path((character_id, event_id)): Path<(Uuid, Uuid)>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    get_owned_character_row(pool, character_id, user.id).await?;
    get_user_anniversary_event(pool, user.id, character_id, event_id).await?;

    sqlx::query("DELETE FROM memory_events WHERE id = $1 AND user_id = $2 AND character_id = $3")
        .bind(event_id)
        .bind(user.id)
        .bind(character_id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete anniversary"))?;

    Ok(StatusCode::NO_CONTENT)
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, NaiveDate, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        AnniversaryCreate, AnniversaryEventRow, AnniversaryUpdate, CalendarMonthQuery,
        NullablePatchField, calendar_items_from_anniversaries, create_anniversary,
        delete_anniversary, get_calendar_month, next_content_with_update,
        resolve_anniversary_occurrence_date, update_anniversary,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000711").expect("uuid should parse"),
            email: "calendar@example.com".to_string(),
            username: "calendar".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn sample_event(
        id: &str,
        title: &str,
        event_date: Option<&str>,
        content: serde_json::Value,
    ) -> AnniversaryEventRow {
        AnniversaryEventRow {
            id: Uuid::parse_str(id).expect("uuid should parse"),
            created_at: DateTime::parse_from_rfc3339("2026-01-01T00:00:00Z")
                .expect("timestamp should parse")
                .with_timezone(&Utc),
            updated_at: DateTime::parse_from_rfc3339("2026-01-01T00:00:00Z")
                .expect("timestamp should parse")
                .with_timezone(&Utc),
            title: title.to_string(),
            event_date: event_date.map(|value| {
                DateTime::parse_from_rfc3339(value)
                    .expect("timestamp should parse")
                    .with_timezone(&Utc)
            }),
            description: Some("fallback note".to_string()),
            content: Some(content),
        }
    }

    #[test]
    fn calendar_public_handler_prep_keeps_python_leap_day_rule() {
        let source = NaiveDate::from_ymd_opt(2024, 2, 29).expect("valid date");
        assert_eq!(
            resolve_anniversary_occurrence_date(source, 2025),
            NaiveDate::from_ymd_opt(2025, 2, 28)
        );
        assert_eq!(
            resolve_anniversary_occurrence_date(source, 2028),
            NaiveDate::from_ymd_opt(2028, 2, 29)
        );
    }

    #[test]
    fn calendar_public_handler_prep_builds_sorted_anniversary_items_only() {
        let events = vec![
            sample_event(
                "00000000-0000-0000-0000-000000000701",
                "非纪念",
                Some("2026-02-01T00:00:00Z"),
                json!({"kind": "task"}),
            ),
            sample_event(
                "00000000-0000-0000-0000-000000000702",
                "闰日",
                Some("2024-02-29T00:00:00Z"),
                json!({"kind": "anniversary", "note": "闰年"}),
            ),
            sample_event(
                "00000000-0000-0000-0000-000000000703",
                "相识",
                None,
                json!({"kind": "anniversary", "date": "2025-02-14", "note": "一起看电影"}),
            ),
        ];

        let items = calendar_items_from_anniversaries(&events, 2025, 2);

        assert_eq!(items.len(), 2);
        assert_eq!(
            items[0].code,
            "anniversary:00000000-0000-0000-0000-000000000703"
        );
        assert_eq!(items[0].date.to_string(), "2025-02-14");
        assert_eq!(items[0].note.as_deref(), Some("一起看电影"));
        assert_eq!(
            items[1].code,
            "anniversary:00000000-0000-0000-0000-000000000702"
        );
        assert_eq!(items[1].date.to_string(), "2025-02-28");
    }

    #[test]
    fn calendar_public_handler_prep_distinguishes_omitted_note_from_null() {
        let omitted: AnniversaryUpdate = serde_json::from_value(json!({})).expect("valid patch");
        let null_note: AnniversaryUpdate =
            serde_json::from_value(json!({"note": null})).expect("valid patch");
        let value_note: AnniversaryUpdate =
            serde_json::from_value(json!({"note": "new"})).expect("valid patch");

        assert_eq!(omitted.note, NullablePatchField::Missing);
        assert_eq!(null_note.note, NullablePatchField::Null);
        assert_eq!(
            value_note.note,
            NullablePatchField::Value("new".to_string())
        );
    }

    #[test]
    fn calendar_public_handler_prep_preserves_content_kind_when_updating_note() {
        let content = next_content_with_update(
            Some(json!({"kind": "anniversary", "date": "2026-06-01", "note": "old"})),
            None,
            NullablePatchField::Null,
        );

        assert_eq!(content["kind"], "anniversary");
        assert_eq!(content["date"], "2026-06-01");
        assert!(content["note"].is_null());
    }

    #[tokio::test]
    async fn get_calendar_month_rejects_bad_year_before_db_pool() {
        let err = get_calendar_month(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000704").expect("uuid should parse"),
            ),
            Query(CalendarMonthQuery {
                year: 2101,
                month: 2,
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("invalid query should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "year must be between 1900 and 2100");
    }

    #[tokio::test]
    async fn get_calendar_month_valid_request_reaches_db_pool_boundary() {
        let err = get_calendar_month(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000704").expect("uuid should parse"),
            ),
            Query(CalendarMonthQuery {
                year: 2026,
                month: 2,
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid query should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_anniversary_rejects_blank_title_before_db_pool() {
        let err = create_anniversary(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000704").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(AnniversaryCreate {
                title: "".to_string(),
                date: NaiveDate::from_ymd_opt(2026, 6, 1).expect("valid date"),
                note: None,
            }),
        )
        .await
        .expect_err("invalid title should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "title must be between 1 and 200 characters");
    }

    #[tokio::test]
    async fn update_anniversary_rejects_oversized_title_before_db_pool() {
        let err = update_anniversary(
            Path((
                Uuid::parse_str("00000000-0000-0000-0000-000000000704").expect("uuid should parse"),
                Uuid::parse_str("00000000-0000-0000-0000-000000000705").expect("uuid should parse"),
            )),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(AnniversaryUpdate {
                title: Some("x".repeat(201)),
                date: None,
                note: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("invalid title should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "title must be between 1 and 200 characters");
    }

    #[tokio::test]
    async fn create_anniversary_valid_request_reaches_db_pool_boundary() {
        let err = create_anniversary(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000704").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(AnniversaryCreate {
                title: "相识纪念".to_string(),
                date: NaiveDate::from_ymd_opt(2026, 6, 1).expect("valid date"),
                note: Some("一起看电影".to_string()),
            }),
        )
        .await
        .expect_err("valid create should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_anniversary_valid_request_reaches_db_pool_boundary() {
        let err = update_anniversary(
            Path((
                Uuid::parse_str("00000000-0000-0000-0000-000000000704").expect("uuid should parse"),
                Uuid::parse_str("00000000-0000-0000-0000-000000000705").expect("uuid should parse"),
            )),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(AnniversaryUpdate {
                title: Some("更新纪念".to_string()),
                date: NaiveDate::from_ymd_opt(2026, 6, 2),
                note: NullablePatchField::Value("更新备注".to_string()),
            }),
        )
        .await
        .expect_err("valid update should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn delete_anniversary_valid_request_reaches_db_pool_boundary() {
        let err = delete_anniversary(
            Path((
                Uuid::parse_str("00000000-0000-0000-0000-000000000704").expect("uuid should parse"),
                Uuid::parse_str("00000000-0000-0000-0000-000000000705").expect("uuid should parse"),
            )),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
