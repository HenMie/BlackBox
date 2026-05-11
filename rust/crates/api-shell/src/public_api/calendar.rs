use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use chrono::{DateTime, Datelike, Duration, NaiveDate, NaiveTime, Utc};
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

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct FestivalDefinition {
    code: &'static str,
    title: &'static str,
    kind: FestivalDateKind,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum FestivalDateKind {
    Solar { month: u32, day: u32 },
    Lunar { month: u32, day: LunarFestivalDay },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum LunarFestivalDay {
    Fixed(u32),
    LastDayOfMonth,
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

#[derive(Debug, Clone, PartialEq, Eq)]
struct FestivalInfo {
    code: &'static str,
    title: &'static str,
    date: NaiveDate,
    is_lunar: bool,
}

const MIN_LUNAR_YEAR: i32 = 1900;
const MAX_LUNAR_YEAR: i32 = 2100;

const LUNAR_YEAR_INFOS: [u32; 201] = [
    0x04bd8, 0x04ae0, 0x0a570, 0x054d5, 0x0d260, 0x0d950, 0x16554, 0x056a0, // 1900-1907
    0x09ad0, 0x055d2, 0x04ae0, 0x0a5b6, 0x0a4d0, 0x0d250, 0x1d255, 0x0b540, // 1908-1915
    0x0d6a0, 0x0ada2, 0x095b0, 0x14977, 0x04970, 0x0a4b0, 0x0b4b5, 0x06a50, // 1916-1923
    0x06d40, 0x1ab54, 0x02b60, 0x09570, 0x052f2, 0x04970, 0x06566, 0x0d4a0, // 1924-1931
    0x0ea50, 0x16a95, 0x05ad0, 0x02b60, 0x186e3, 0x092e0, 0x1c8d7, 0x0c950, // 1932-1939
    0x0d4a0, 0x1d8a6, 0x0b550, 0x056a0, 0x1a5b4, 0x025d0, 0x092d0, 0x0d2b2, // 1940-1947
    0x0a950, 0x0b557, 0x06ca0, 0x0b550, 0x15355, 0x04da0, 0x0a5b0, 0x14573, // 1948-1955
    0x052b0, 0x0a9a8, 0x0e950, 0x06aa0, 0x0aea6, 0x0ab50, 0x04b60, 0x0aae4, // 1956-1963
    0x0a570, 0x05260, 0x0f263, 0x0d950, 0x05b57, 0x056a0, 0x096d0, 0x04dd5, // 1964-1971
    0x04ad0, 0x0a4d0, 0x0d4d4, 0x0d250, 0x0d558, 0x0b540, 0x0b6a0, 0x195a6, // 1972-1979
    0x095b0, 0x049b0, 0x0a974, 0x0a4b0, 0x0b27a, 0x06a50, 0x06d40, 0x0af46, // 1980-1987
    0x0ab60, 0x09570, 0x04af5, 0x04970, 0x064b0, 0x074a3, 0x0ea50, 0x06b58, // 1988-1995
    0x05ac0, 0x0ab60, 0x096d5, 0x092e0, 0x0c960, 0x0d954, 0x0d4a0, 0x0da50, // 1996-2003
    0x07552, 0x056a0, 0x0abb7, 0x025d0, 0x092d0, 0x0cab5, 0x0a950, 0x0b4a0, // 2004-2011
    0x0baa4, 0x0ad50, 0x055d9, 0x04ba0, 0x0a5b0, 0x15176, 0x052b0, 0x0a930, // 2012-2019
    0x07954, 0x06aa0, 0x0ad50, 0x05b52, 0x04b60, 0x0a6e6, 0x0a4e0, 0x0d260, // 2020-2027
    0x0ea65, 0x0d530, 0x05aa0, 0x076a3, 0x096d0, 0x04afb, 0x04ad0, 0x0a4d0, // 2028-2035
    0x1d0b6, 0x0d250, 0x0d520, 0x0dd45, 0x0b5a0, 0x056d0, 0x055b2, 0x049b0, // 2036-2043
    0x0a577, 0x0a4b0, 0x0aa50, 0x1b255, 0x06d20, 0x0ada0, 0x14b63, 0x09370, // 2044-2051
    0x049f8, 0x04970, 0x064b0, 0x168a6, 0x0ea50, 0x06b20, 0x1a6c4, 0x0aae0, // 2052-2059
    0x092e0, 0x0d2e3, 0x0c960, 0x0d557, 0x0d4a0, 0x0da50, 0x05d55, 0x056a0, // 2060-2067
    0x0a6d0, 0x055d4, 0x052d0, 0x0a9b8, 0x0a950, 0x0b4a0, 0x0b6a6, 0x0ad50, // 2068-2075
    0x055a0, 0x0aba4, 0x0a5b0, 0x052b0, 0x0b273, 0x06930, 0x07337, 0x06aa0, // 2076-2083
    0x0ad50, 0x14b55, 0x04b60, 0x0a570, 0x054e4, 0x0d260, 0x0e968, 0x0d520, // 2084-2091
    0x0daa0, 0x16aa6, 0x056d0, 0x04ae0, 0x0a9d4, 0x0a4d0, 0x0d150, 0x0f252, // 2092-2099
    0x0d520, // 2100-2100
];

const SOLAR_FESTIVALS: &[FestivalDefinition] = &[
    FestivalDefinition {
        code: "new_year",
        title: "元旦",
        kind: FestivalDateKind::Solar { month: 1, day: 1 },
    },
    FestivalDefinition {
        code: "valentines_day",
        title: "情人节",
        kind: FestivalDateKind::Solar { month: 2, day: 14 },
    },
    FestivalDefinition {
        code: "womens_day",
        title: "妇女节",
        kind: FestivalDateKind::Solar { month: 3, day: 8 },
    },
    FestivalDefinition {
        code: "labor_day",
        title: "劳动节",
        kind: FestivalDateKind::Solar { month: 5, day: 1 },
    },
    FestivalDefinition {
        code: "childrens_day",
        title: "儿童节",
        kind: FestivalDateKind::Solar { month: 6, day: 1 },
    },
    FestivalDefinition {
        code: "ccp_anniversary",
        title: "建党节",
        kind: FestivalDateKind::Solar { month: 7, day: 1 },
    },
    FestivalDefinition {
        code: "army_day",
        title: "建军节",
        kind: FestivalDateKind::Solar { month: 8, day: 1 },
    },
    FestivalDefinition {
        code: "teachers_day",
        title: "教师节",
        kind: FestivalDateKind::Solar { month: 9, day: 10 },
    },
    FestivalDefinition {
        code: "national_day",
        title: "国庆节",
        kind: FestivalDateKind::Solar { month: 10, day: 1 },
    },
    FestivalDefinition {
        code: "christmas",
        title: "圣诞节",
        kind: FestivalDateKind::Solar { month: 12, day: 25 },
    },
];

const LUNAR_FESTIVALS: &[FestivalDefinition] = &[
    FestivalDefinition {
        code: "spring_festival",
        title: "春节",
        kind: FestivalDateKind::Lunar {
            month: 1,
            day: LunarFestivalDay::Fixed(1),
        },
    },
    FestivalDefinition {
        code: "lantern",
        title: "元宵节",
        kind: FestivalDateKind::Lunar {
            month: 1,
            day: LunarFestivalDay::Fixed(15),
        },
    },
    FestivalDefinition {
        code: "dragon_boat",
        title: "端午节",
        kind: FestivalDateKind::Lunar {
            month: 5,
            day: LunarFestivalDay::Fixed(5),
        },
    },
    FestivalDefinition {
        code: "qixi",
        title: "七夕",
        kind: FestivalDateKind::Lunar {
            month: 7,
            day: LunarFestivalDay::Fixed(7),
        },
    },
    FestivalDefinition {
        code: "mid_autumn",
        title: "中秋节",
        kind: FestivalDateKind::Lunar {
            month: 8,
            day: LunarFestivalDay::Fixed(15),
        },
    },
    FestivalDefinition {
        code: "double_ninth",
        title: "重阳节",
        kind: FestivalDateKind::Lunar {
            month: 9,
            day: LunarFestivalDay::Fixed(9),
        },
    },
    FestivalDefinition {
        code: "laba",
        title: "腊八节",
        kind: FestivalDateKind::Lunar {
            month: 12,
            day: LunarFestivalDay::Fixed(8),
        },
    },
    FestivalDefinition {
        code: "new_years_eve",
        title: "除夕",
        kind: FestivalDateKind::Lunar {
            month: 12,
            day: LunarFestivalDay::LastDayOfMonth,
        },
    },
];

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

fn parse_lunar_leap(year_info: u32) -> Option<(u32, u32)> {
    let leap_month = year_info % 16;
    let leap_days = match leap_month {
        0 => 0,
        1..=12 => ((year_info >> 16) % 2) + 29,
        _ => return None,
    };
    Some((leap_month, leap_days))
}

fn parse_lunar_year_days(year_info: u32) -> Option<u32> {
    let (_, leap_days) = parse_lunar_leap(year_info)?;
    let mut days = leap_days;
    for month in 1..=12 {
        days += ((year_info >> (16 - month)) % 2) + 29;
    }
    Some(days)
}

fn lunar_year_info(year: i32) -> Option<u32> {
    if !(MIN_LUNAR_YEAR..=MAX_LUNAR_YEAR).contains(&year) {
        return None;
    }
    LUNAR_YEAR_INFOS
        .get((year - MIN_LUNAR_YEAR) as usize)
        .copied()
}

fn lunar_leap_month(year: i32) -> Option<u32> {
    let year_info = lunar_year_info(year)?;
    parse_lunar_leap(year_info).map(|(month, _)| month)
}

fn iter_lunar_year_month(year: i32) -> Option<Vec<(u32, u32, u32)>> {
    let year_info = lunar_year_info(year)?;
    let (leap_month, leap_days) = parse_lunar_leap(year_info)?;
    let mut months = Vec::with_capacity(if leap_month > 0 { 13 } else { 12 });
    for month in 1..=12 {
        let days = ((year_info >> (16 - month)) % 2) + 29;
        months.push((month, days, 0));
        if leap_month == month {
            months.push((month, leap_days, 1));
        }
    }
    Some(months)
}

fn lunar_month_days(year: i32, month: u32, leap: u32) -> Option<u32> {
    iter_lunar_year_month(year)?
        .into_iter()
        .find_map(|(candidate_month, days, candidate_leap)| {
            (candidate_month == month && candidate_leap == leap).then_some(days)
        })
}

fn lunar_ymd_to_offset(year: i32, month: u32, day: u32, leap: u32) -> Option<i64> {
    lunar_year_info(year)?;
    let mut offset: i64 = 0;
    for candidate_year in MIN_LUNAR_YEAR..year {
        let year_info = lunar_year_info(candidate_year)?;
        offset += i64::from(parse_lunar_year_days(year_info)?);
    }
    for (candidate_month, days, candidate_leap) in iter_lunar_year_month(year)? {
        if candidate_month == month && candidate_leap == leap {
            if (1..=days).contains(&day) {
                return Some(offset + i64::from(day - 1));
            }
            return None;
        }
        offset += i64::from(days);
    }
    None
}

fn lunar_to_solar_date(year: i32, month: u32, day: LunarFestivalDay) -> Option<NaiveDate> {
    let target_day = match day {
        LunarFestivalDay::Fixed(day) => day,
        LunarFestivalDay::LastDayOfMonth => lunar_month_days(year, month, 0)?,
    };
    let offset = lunar_ymd_to_offset(year, month, target_day, 0)?;
    NaiveDate::from_ymd_opt(1900, 1, 31)?.checked_add_signed(Duration::days(offset))
}

fn resolve_lunar_festival_date(
    festival_year: i32,
    month: u32,
    day: LunarFestivalDay,
) -> Option<NaiveDate> {
    // Python borax's LunarFestival default leap handling returns two dates for a
    // leap lunar month and `.at(year=...)` raises; the Python service catches
    // that and omits the festival for that lunar year. Mirror that current
    // production behavior instead of synthesizing a single owner-changing value.
    if lunar_leap_month(festival_year)? == month {
        return None;
    }
    lunar_to_solar_date(festival_year, month, day)
}

fn get_festivals_for_month(year: i32, month: u32) -> Vec<FestivalInfo> {
    let mut results = Vec::new();

    for festival in SOLAR_FESTIVALS {
        let FestivalDateKind::Solar {
            month: festival_month,
            day,
        } = festival.kind
        else {
            continue;
        };
        if festival_month == month {
            if let Some(date) = NaiveDate::from_ymd_opt(year, festival_month, day) {
                results.push(FestivalInfo {
                    code: festival.code,
                    title: festival.title,
                    date,
                    is_lunar: false,
                });
            }
        }
    }

    for festival in LUNAR_FESTIVALS {
        let FestivalDateKind::Lunar {
            month: festival_month,
            day,
        } = festival.kind
        else {
            continue;
        };
        let mut seen_dates = Vec::new();
        for festival_year in [year, year - 1] {
            let Some(date) = resolve_lunar_festival_date(festival_year, festival_month, day) else {
                continue;
            };
            if date.year() == year && date.month() == month && !seen_dates.contains(&date) {
                seen_dates.push(date);
                results.push(FestivalInfo {
                    code: festival.code,
                    title: festival.title,
                    date,
                    is_lunar: true,
                });
            }
        }
    }

    // The Python service's Qingming branch currently returns no value because
    // the invoked borax APIs are absent in the pinned version. Keep Rust parity
    // with the observed production helper and do not add Qingming implicitly.

    results.sort_by(|left, right| {
        left.date
            .cmp(&right.date)
            .then_with(|| left.code.cmp(&right.code))
    });
    results
}

fn calendar_items_from_festivals(year: i32, month: u32) -> Vec<CalendarItemResponse> {
    get_festivals_for_month(year, month)
        .into_iter()
        .map(|festival| CalendarItemResponse {
            item_type: "festival".to_string(),
            code: festival.code.to_string(),
            title: festival.title.to_string(),
            date: festival.date,
            note: None,
            is_lunar: Some(festival.is_lunar),
        })
        .collect()
}

fn sort_calendar_items(items: &mut [CalendarItemResponse]) {
    items.sort_by(|left, right| {
        left.date
            .cmp(&right.date)
            .then_with(|| left.item_type.cmp(&right.item_type))
            .then_with(|| left.title.cmp(&right.title))
    });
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

    let anniversaries = load_anniversary_events(pool, user.id, character_id).await?;
    let mut items = calendar_items_from_anniversaries(&anniversaries, query.year, query.month);
    if character.festivals_enabled {
        items.extend(calendar_items_from_festivals(query.year, query.month));
        sort_calendar_items(&mut items);
    }
    Ok(Json(CalendarMonthResponse {
        year: query.year,
        month: query.month,
        items,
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
        NullablePatchField, calendar_items_from_anniversaries, calendar_items_from_festivals,
        create_anniversary, delete_anniversary, get_calendar_month, get_festivals_for_month,
        next_content_with_update, resolve_anniversary_occurrence_date, update_anniversary,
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
    fn calendar_public_handler_prep_resolves_solar_and_lunar_festivals_like_python_borax() {
        let festivals = get_festivals_for_month(2026, 2);
        let snapshot: Vec<_> = festivals
            .iter()
            .map(|festival| {
                (
                    festival.code,
                    festival.title,
                    festival.date.to_string(),
                    festival.is_lunar,
                )
            })
            .collect();

        assert_eq!(
            snapshot,
            vec![
                ("valentines_day", "情人节", "2026-02-14".to_string(), false),
                ("new_years_eve", "除夕", "2026-02-16".to_string(), true),
                ("spring_festival", "春节", "2026-02-17".to_string(), true),
            ]
        );
    }

    #[test]
    fn calendar_public_handler_prep_keeps_lunar_year_boundary_and_qingming_parity() {
        let january_2027 = get_festivals_for_month(2027, 1);
        assert!(january_2027.iter().any(|festival| festival.code == "laba"
            && festival.date.to_string() == "2027-01-15"
            && festival.is_lunar));

        // The current Python helper catches the pinned borax Qingming API miss
        // and returns no Qingming item. Rust keeps that observable behavior.
        let april_2026 = get_festivals_for_month(2026, 4);
        assert!(
            !april_2026
                .iter()
                .any(|festival| festival.code == "qingming")
        );
    }

    #[test]
    fn calendar_public_handler_prep_builds_festival_items_for_enabled_characters() {
        let items = calendar_items_from_festivals(2026, 10);
        assert_eq!(
            items
                .iter()
                .map(|item| (
                    item.item_type.as_str(),
                    item.code.as_str(),
                    item.title.as_str(),
                    item.date.to_string(),
                    item.is_lunar,
                ))
                .collect::<Vec<_>>(),
            vec![
                (
                    "festival",
                    "national_day",
                    "国庆节",
                    "2026-10-01".to_string(),
                    Some(false),
                ),
                (
                    "festival",
                    "double_ninth",
                    "重阳节",
                    "2026-10-18".to_string(),
                    Some(true),
                ),
            ]
        );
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
