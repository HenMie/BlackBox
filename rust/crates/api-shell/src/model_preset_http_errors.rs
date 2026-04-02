use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetHttpErrorCase {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetHttpErrorContracts {
    pub not_found: ModelPresetHttpErrorCase,
}

pub fn model_preset_http_error_contracts() -> ModelPresetHttpErrorContracts {
    ModelPresetHttpErrorContracts {
        not_found: ModelPresetHttpErrorCase {
            status_code: 404,
            detail: "Model Preset not found".to_string(),
        },
    }
}

pub fn materialize_model_preset_not_found_error() -> ModelPresetHttpErrorCase {
    model_preset_http_error_contracts().not_found
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        ModelPresetHttpErrorContracts, materialize_model_preset_not_found_error,
        model_preset_http_error_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn model_preset_http_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("model_preset_http_error_contracts.json"))
            .expect("fixture should exist");
        let contracts: ModelPresetHttpErrorContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(model_preset_http_error_contracts(), contracts);
    }

    #[test]
    fn materialize_model_preset_not_found_error_reuses_contract() {
        let contracts = model_preset_http_error_contracts();
        assert_eq!(
            materialize_model_preset_not_found_error(),
            contracts.not_found
        );
    }

    #[test]
    fn model_preset_http_error_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("model_preset_http_error_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "model preset http error contracts should stay object-shaped"
        );
    }
}
