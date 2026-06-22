use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerPackCreateContract {
    pub name: String,
    pub cover_url: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerPackResponseContract {
    pub id: Uuid,
    pub created_at: String,
    pub updated_at: String,
    pub name: String,
    pub cover_url: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerCreateContract {
    pub media_asset_id: Uuid,
    pub tags: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerUpdateContract {
    pub tags: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerResponseContract {
    pub id: Uuid,
    pub created_at: String,
    pub pack_id: Uuid,
    pub media_asset_id: Uuid,
    pub tags: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerPackWithStickersContract {
    pub id: Uuid,
    pub created_at: String,
    pub updated_at: String,
    pub name: String,
    pub cover_url: Option<String>,
    pub stickers: Vec<StickerResponseContract>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AutoTagRequestContract {
    pub media_asset_id: Uuid,
    pub locale: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AutoTagResponseContract {
    pub tags: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct StickerMatchResultContract {
    pub sticker_id: Uuid,
    pub media_asset_id: Uuid,
    pub tags: String,
    pub score: f64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerSearchQueryContract {
    pub q: String,
    pub min_length: u32,
    pub max_length: u32,
    pub limit: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct StickerConstraintsContract {
    pub max_size_mb: u32,
    pub max_size_bytes: u64,
    pub pack_name_max_length: u32,
    pub tags_max_length: u32,
    pub auto_tag_locale_pattern: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct StickerContracts {
    pub pack_create_request: StickerPackCreateContract,
    pub pack_response: StickerPackResponseContract,
    pub pack_with_stickers_response: StickerPackWithStickersContract,
    pub sticker_create_request: StickerCreateContract,
    pub sticker_update_request: StickerUpdateContract,
    pub sticker_response: StickerResponseContract,
    pub search_query: StickerSearchQueryContract,
    pub match_result: StickerMatchResultContract,
    pub auto_tag_request: AutoTagRequestContract,
    pub auto_tag_response: AutoTagResponseContract,
    pub constraints: StickerConstraintsContract,
    pub stop_line: String,
}

pub fn sticker_contracts() -> StickerContracts {
    let pack_id =
        Uuid::parse_str("00000000-0000-0000-0000-000000000401").expect("valid fixture uuid");
    let media_asset_id =
        Uuid::parse_str("00000000-0000-0000-0000-000000000402").expect("valid fixture uuid");
    let sticker_id =
        Uuid::parse_str("00000000-0000-0000-0000-000000000403").expect("valid fixture uuid");
    let pack_response = StickerPackResponseContract {
        id: pack_id,
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        name: "猫猫表情".to_string(),
        cover_url: Some("/uploads/stickers/cat-cover.png".to_string()),
    };
    let sticker_response = StickerResponseContract {
        id: sticker_id,
        created_at: "2026-01-01T00:00:00Z".to_string(),
        pack_id,
        media_asset_id,
        tags: "开心,猫,挥手".to_string(),
    };

    StickerContracts {
        pack_create_request: StickerPackCreateContract {
            name: "猫猫表情".to_string(),
            cover_url: Some("/uploads/stickers/cat-cover.png".to_string()),
        },
        pack_response: pack_response.clone(),
        pack_with_stickers_response: StickerPackWithStickersContract {
            id: pack_response.id,
            created_at: pack_response.created_at,
            updated_at: pack_response.updated_at,
            name: pack_response.name,
            cover_url: pack_response.cover_url,
            stickers: vec![sticker_response.clone()],
        },
        sticker_create_request: StickerCreateContract {
            media_asset_id,
            tags: "开心,猫,挥手".to_string(),
        },
        sticker_update_request: StickerUpdateContract {
            tags: Some("开心,猫,打招呼".to_string()),
        },
        sticker_response: sticker_response.clone(),
        search_query: StickerSearchQueryContract {
            q: "猫".to_string(),
            min_length: 1,
            max_length: 100,
            limit: 50,
        },
        match_result: StickerMatchResultContract {
            sticker_id,
            media_asset_id,
            tags: sticker_response.tags,
            score: 1.0,
        },
        auto_tag_request: AutoTagRequestContract {
            media_asset_id,
            locale: "zh-CN".to_string(),
        },
        auto_tag_response: AutoTagResponseContract {
            tags: vec!["开心".to_string(), "猫".to_string(), "挥手".to_string()],
        },
        constraints: StickerConstraintsContract {
            max_size_mb: 5,
            max_size_bytes: 5 * 1024 * 1024,
            pack_name_max_length: 100,
            tags_max_length: 1000,
            auto_tag_locale_pattern: "^(zh-CN|en)$".to_string(),
        },
        stop_line: "Sticker contracts now support the Rust-owned /api/v1/stickers route-family: gateway exact/regex routing migrates pack/sticker/search/match handlers and POST/OPTIONS auto-tag Vision generation to Rust while generated-image media runtime, broad MediaAsset storage/artifact ownership transfer, broad /api cutover, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked.".to_string(),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{StickerContracts, sticker_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn sticker_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("sticker_contracts.json"))
            .expect("fixture should exist");
        let contracts: StickerContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(sticker_contracts(), contracts);
    }

    #[test]
    fn sticker_contracts_lock_python_size_and_locale_semantics() {
        let contracts = sticker_contracts();
        assert_eq!(contracts.constraints.max_size_mb, 5);
        assert_eq!(contracts.constraints.max_size_bytes, 5 * 1024 * 1024);
        assert_eq!(
            contracts.constraints.auto_tag_locale_pattern,
            "^(zh-CN|en)$"
        );
        assert_eq!(contracts.search_query.limit, 50);
    }

    #[test]
    fn sticker_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("sticker_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "sticker contracts should stay object-shaped"
        );
    }
}
