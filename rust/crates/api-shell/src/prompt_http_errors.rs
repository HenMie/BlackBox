use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PromptHttpErrorCase {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PromptHttpErrorContracts {
    pub template_not_found: PromptHttpErrorCase,
    pub scheme_not_found: PromptHttpErrorCase,
    pub block_not_found: PromptHttpErrorCase,
}

pub fn prompt_http_error_contracts() -> PromptHttpErrorContracts {
    PromptHttpErrorContracts {
        template_not_found: PromptHttpErrorCase {
            status_code: 404,
            detail: "Prompt Template not found".to_string(),
        },
        scheme_not_found: PromptHttpErrorCase {
            status_code: 404,
            detail: "Prompt Scheme not found".to_string(),
        },
        block_not_found: PromptHttpErrorCase {
            status_code: 404,
            detail: "Block not found".to_string(),
        },
    }
}

pub fn materialize_prompt_template_not_found_error() -> PromptHttpErrorCase {
    prompt_http_error_contracts().template_not_found
}

pub fn materialize_prompt_block_not_found_error() -> PromptHttpErrorCase {
    prompt_http_error_contracts().block_not_found
}

pub fn materialize_prompt_scheme_not_found_error() -> PromptHttpErrorCase {
    prompt_http_error_contracts().scheme_not_found
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        PromptHttpErrorContracts, materialize_prompt_block_not_found_error,
        materialize_prompt_scheme_not_found_error, materialize_prompt_template_not_found_error,
        prompt_http_error_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn prompt_http_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("prompt_http_error_contracts.json"))
            .expect("fixture should exist");
        let contracts: PromptHttpErrorContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(prompt_http_error_contracts(), contracts);
    }

    #[test]
    fn materializers_reuse_contract() {
        let contracts = prompt_http_error_contracts();
        assert_eq!(
            materialize_prompt_template_not_found_error(),
            contracts.template_not_found
        );
        assert_eq!(
            materialize_prompt_scheme_not_found_error(),
            contracts.scheme_not_found
        );
        assert_eq!(
            materialize_prompt_block_not_found_error(),
            contracts.block_not_found
        );
    }

    #[test]
    fn prompt_http_error_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("prompt_http_error_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "prompt http error contracts should stay object-shaped"
        );
    }
}
