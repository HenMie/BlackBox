use chrono::NaiveDate;
use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CalendarItemContract {
    #[serde(rename = "type")]
    pub item_type: String,
    pub code: String,
    pub title: String,
    pub date: NaiveDate,
    pub note: Option<String>,
    pub is_lunar: Option<bool>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CalendarMonthResponseContract {
    pub year: i32,
    pub month: u8,
    pub items: Vec<CalendarItemContract>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AnniversaryCreateContract {
    pub title: String,
    pub date: NaiveDate,
    pub note: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AnniversaryResponseContract {
    pub id: Uuid,
    pub created_at: String,
    pub updated_at: String,
    pub title: String,
    pub date: Option<NaiveDate>,
    pub note: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CalendarLeapDayOccurrenceContract {
    pub source_date: NaiveDate,
    pub target_year: i32,
    pub occurrence_date: NaiveDate,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CalendarContracts {
    pub month_response: CalendarMonthResponseContract,
    pub anniversary_create_request: AnniversaryCreateContract,
    pub anniversary_response: AnniversaryResponseContract,
    pub leap_day_occurrence: CalendarLeapDayOccurrenceContract,
    pub stop_line: String,
}

pub fn calendar_contracts() -> CalendarContracts {
    CalendarContracts {
        month_response: CalendarMonthResponseContract {
            year: 2026,
            month: 2,
            items: vec![
                CalendarItemContract {
                    item_type: "festival".to_string(),
                    code: "valentines_day".to_string(),
                    title: "情人节".to_string(),
                    date: NaiveDate::from_ymd_opt(2026, 2, 14).expect("valid fixture date"),
                    note: None,
                    is_lunar: Some(false),
                },
                CalendarItemContract {
                    item_type: "anniversary".to_string(),
                    code: "anniversary:00000000-0000-0000-0000-000000000301".to_string(),
                    title: "相识纪念".to_string(),
                    date: NaiveDate::from_ymd_opt(2026, 2, 14).expect("valid fixture date"),
                    note: Some("一起看电影".to_string()),
                    is_lunar: None,
                },
            ],
        },
        anniversary_create_request: AnniversaryCreateContract {
            title: "相识纪念".to_string(),
            date: NaiveDate::from_ymd_opt(2026, 6, 1).expect("valid fixture date"),
            note: Some("第一天".to_string()),
        },
        anniversary_response: AnniversaryResponseContract {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000302")
                .expect("valid fixture uuid"),
            created_at: "2026-01-01T00:00:00Z".to_string(),
            updated_at: "2026-01-01T00:00:00Z".to_string(),
            title: "相识纪念".to_string(),
            date: Some(NaiveDate::from_ymd_opt(2026, 6, 1).expect("valid fixture date")),
            note: Some("第一天".to_string()),
        },
        leap_day_occurrence: CalendarLeapDayOccurrenceContract {
            source_date: NaiveDate::from_ymd_opt(2024, 2, 29).expect("valid fixture date"),
            target_year: 2025,
            occurrence_date: NaiveDate::from_ymd_opt(2025, 2, 28).expect("valid fixture date"),
        },
        stop_line: "Calendar contracts now support the Rust-owned calendar route-family: nginx regex routing sends calendar month/festival GET/OPTIONS reads and anniversary MemoryEvent create/update/delete writes to Rust with no mounted Python calendar rollback target, but does not migrate Vision auto-tag runtime ownership, MediaAsset storage/artifact ownership transfer, broad /api cutover, runtime/scheduler handoff, approval/review closure, or Python retirement.".to_string(),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{CalendarContracts, calendar_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn calendar_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("calendar_contracts.json"))
            .expect("fixture should exist");
        let contracts: CalendarContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(calendar_contracts(), contracts);
    }

    #[test]
    fn calendar_contracts_keep_leap_day_python_semantics() {
        let contracts = calendar_contracts();
        assert_eq!(
            contracts.leap_day_occurrence.source_date.to_string(),
            "2024-02-29"
        );
        assert_eq!(contracts.leap_day_occurrence.target_year, 2025);
        assert_eq!(
            contracts.leap_day_occurrence.occurrence_date.to_string(),
            "2025-02-28"
        );
    }

    #[test]
    fn calendar_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("calendar_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "calendar contracts should stay object-shaped"
        );
    }
}
