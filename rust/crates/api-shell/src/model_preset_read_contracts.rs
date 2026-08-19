use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ModelPresetReadResponseContract {
    pub id: String,
    pub created_at: String,
    pub updated_at: String,
    pub name: String,
    pub provider: String,
    pub base_url: Option<String>,
    pub key_hint: Option<String>,
    pub model_name: String,
    pub catalog_provider_id: Option<String>,
    pub catalog_model_id: Option<String>,
    pub max_output_tokens: i32,
    pub capabilities: serde_json::Value,
    pub is_enabled: bool,
    pub preset_type: String,
    pub input_price_per_million: f64,
    pub cache_write_input_price_per_million: f64,
    pub cache_read_input_price_per_million: f64,
    pub output_price_per_million: f64,
    pub is_valid: bool,
    pub is_global: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ModelPresetReadContracts {
    pub list_response: Vec<ModelPresetReadResponseContract>,
    pub detail_response: ModelPresetReadResponseContract,
}

pub fn model_preset_read_contracts() -> ModelPresetReadContracts {
    let global = ModelPresetReadResponseContract {
        id: "00000000-0000-0000-0000-000000000080".to_string(),
        created_at: "2026-02-01T00:00:00Z".to_string(),
        updated_at: "2026-02-01T00:00:00Z".to_string(),
        name: "Global Preset".to_string(),
        provider: "openai".to_string(),
        base_url: Some("https://example.com/v1".to_string()),
        key_hint: Some("sk-a...7890".to_string()),
        model_name: "gpt-4o-mini".to_string(),
        catalog_provider_id: None,
        catalog_model_id: None,
        max_output_tokens: 65_535,
        capabilities: serde_json::json!({
            "temperature": true,
            "top_p": true,
            "reasoning": false,
            "thinking": false,
            "reasoning_efforts": [],
        }),
        is_enabled: true,
        preset_type: "text".to_string(),
        input_price_per_million: 1.25,
        cache_write_input_price_per_million: 0.15,
        cache_read_input_price_per_million: 0.0,
        output_price_per_million: 4.5,
        is_valid: false,
        is_global: true,
    };
    let admin_image = ModelPresetReadResponseContract {
        id: "00000000-0000-0000-0000-000000000081".to_string(),
        created_at: "2026-02-02T00:00:00Z".to_string(),
        updated_at: "2026-02-02T00:00:00Z".to_string(),
        name: "Admin Image Preset".to_string(),
        provider: "novelai".to_string(),
        base_url: None,
        key_hint: Some("nk-a...4567".to_string()),
        model_name: "nai-diffusion-4-5-full".to_string(),
        catalog_provider_id: None,
        catalog_model_id: None,
        max_output_tokens: 4_096,
        capabilities: serde_json::json!({
            "temperature": false,
            "top_p": false,
            "reasoning": false,
            "thinking": false,
            "reasoning_efforts": [],
        }),
        is_enabled: true,
        preset_type: "image_generation".to_string(),
        input_price_per_million: 0.0,
        cache_write_input_price_per_million: 0.0,
        cache_read_input_price_per_million: 0.0,
        output_price_per_million: 0.0,
        is_valid: true,
        is_global: true,
    };

    ModelPresetReadContracts {
        list_response: vec![global, admin_image.clone()],
        detail_response: admin_image,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{ModelPresetReadContracts, model_preset_read_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn model_preset_read_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("model_preset_read_contracts.json"))
            .expect("fixture should exist");
        let contracts: ModelPresetReadContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(model_preset_read_contracts(), contracts);
    }

    #[test]
    fn model_preset_read_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("model_preset_read_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "model preset read contracts should stay object-shaped"
        );
    }
}
