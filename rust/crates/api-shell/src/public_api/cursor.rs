use base64::{Engine as _, engine::general_purpose::URL_SAFE_NO_PAD};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use uuid::Uuid;

use super::error::ApiError;

pub const DEFAULT_PAGE_SIZE: u32 = 50;
pub const MAX_PAGE_SIZE: u32 = 100;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct TimestampCursor {
    pub timestamp: DateTime<Utc>,
    pub id: Uuid,
}

pub fn page_size(requested: Option<u32>) -> Result<u32, ApiError> {
    let limit = requested.unwrap_or(DEFAULT_PAGE_SIZE);
    if limit == 0 || limit > MAX_PAGE_SIZE {
        return Err(ApiError::bad_request(format!(
            "limit must be between 1 and {MAX_PAGE_SIZE}"
        )));
    }
    Ok(limit)
}

pub fn encode(cursor: &TimestampCursor) -> Result<String, ApiError> {
    let json = serde_json::to_vec(cursor)
        .map_err(|_| ApiError::internal("Failed to encode pagination cursor"))?;
    Ok(URL_SAFE_NO_PAD.encode(json))
}

pub fn decode(raw: Option<&str>) -> Result<Option<TimestampCursor>, ApiError> {
    let Some(raw) = raw else {
        return Ok(None);
    };
    if raw.is_empty() || raw != raw.trim() {
        return Err(ApiError::bad_request("Invalid pagination cursor"));
    }
    let bytes = URL_SAFE_NO_PAD
        .decode(raw)
        .map_err(|_| ApiError::bad_request("Invalid pagination cursor"))?;
    let cursor = serde_json::from_slice(&bytes)
        .map_err(|_| ApiError::bad_request("Invalid pagination cursor"))?;
    Ok(Some(cursor))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cursor_round_trips_and_rejects_invalid_input() {
        let cursor = TimestampCursor {
            timestamp: "2026-08-21T01:02:03Z".parse().unwrap(),
            id: Uuid::parse_str("68cc3e20-bda7-4d56-bf3e-3d3efbf4c966").unwrap(),
        };
        let encoded = encode(&cursor).unwrap();
        assert_eq!(decode(Some(&encoded)).unwrap(), Some(cursor));
        assert!(decode(Some("not-base64!")).is_err());
    }

    #[test]
    fn page_size_is_bounded() {
        assert_eq!(page_size(None).unwrap(), DEFAULT_PAGE_SIZE);
        assert!(page_size(Some(0)).is_err());
        assert!(page_size(Some(MAX_PAGE_SIZE + 1)).is_err());
    }
}
