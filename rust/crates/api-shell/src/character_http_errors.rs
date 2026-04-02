use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterHttpErrorCase {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CharacterHttpErrorContracts {
    pub not_found: CharacterHttpErrorCase,
}

pub fn character_http_error_contracts() -> CharacterHttpErrorContracts {
    CharacterHttpErrorContracts {
        not_found: CharacterHttpErrorCase {
            status_code: 404,
            detail: "Ai Character not found".to_string(),
        },
    }
}

pub fn materialize_character_not_found_error() -> CharacterHttpErrorCase {
    character_http_error_contracts().not_found
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        CharacterHttpErrorContracts, character_http_error_contracts,
        materialize_character_not_found_error,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn character_http_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("character_http_error_contracts.json"))
            .expect("fixture should exist");
        let contracts: CharacterHttpErrorContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(character_http_error_contracts(), contracts);
    }

    #[test]
    fn materialize_character_not_found_error_reuses_contract() {
        let contracts = character_http_error_contracts();
        assert_eq!(materialize_character_not_found_error(), contracts.not_found);
    }

    #[test]
    fn character_http_error_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("character_http_error_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "character http error contracts should stay object-shaped"
        );
    }
}
