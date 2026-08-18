use serde::{Deserialize, Serialize};

const VALID_PRESET_TYPES: [&str; 2] = ["image_generation", "text"];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetRequestFilterCase {
    pub name: String,
    pub input: String,
    pub expected: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetInvalidRequestFilterContract {
    pub input: String,
    pub message_contains: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetContracts {
    pub request_filter_cases: Vec<ModelPresetRequestFilterCase>,
    pub invalid_request_filter: ModelPresetInvalidRequestFilterContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetRequestFilterRequest {
    pub preset_type: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetRequestFilterResponseContract {
    pub preset_type: String,
}

pub fn model_preset_contracts() -> ModelPresetContracts {
    ModelPresetContracts {
        request_filter_cases: vec![
            ModelPresetRequestFilterCase {
                name: "image_generation".to_string(),
                input: "image_generation".to_string(),
                expected: "image_generation".to_string(),
            },
            ModelPresetRequestFilterCase {
                name: "text".to_string(),
                input: "text".to_string(),
                expected: "text".to_string(),
            },
        ],
        invalid_request_filter: ModelPresetInvalidRequestFilterContract {
            input: "bogus".to_string(),
            message_contains: "Invalid preset_type.".to_string(),
        },
    }
}

pub fn resolve_model_preset_request_filter(raw: &str) -> Result<String, String> {
    if VALID_PRESET_TYPES.contains(&raw) {
        return Ok(raw.to_string());
    }
    Err(format!(
        "Invalid preset_type. Must be one of: {:?}",
        VALID_PRESET_TYPES
    ))
}

pub fn materialize_model_preset_request_filter(
    request: &ModelPresetRequestFilterRequest,
) -> Result<ModelPresetRequestFilterResponseContract, String> {
    Ok(ModelPresetRequestFilterResponseContract {
        preset_type: resolve_model_preset_request_filter(&request.preset_type)?,
    })
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{
        ModelPresetContracts, ModelPresetRequestFilterRequest,
        materialize_model_preset_request_filter, model_preset_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn model_preset_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("model_preset_contracts.json"))
            .expect("fixture should exist");
        let contracts: ModelPresetContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(model_preset_contracts(), contracts);
    }

    #[test]
    fn request_filter_materialization_accepts_current_type() {
        let response = materialize_model_preset_request_filter(&ModelPresetRequestFilterRequest {
            preset_type: "image_generation".to_string(),
        })
        .expect("filter should resolve");

        assert_eq!(response.preset_type, "image_generation");
    }
}
