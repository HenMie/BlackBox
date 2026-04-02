use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderCredentialHttpErrorCase {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderCredentialHttpErrorContracts {
    pub not_found: ProviderCredentialHttpErrorCase,
}

pub fn provider_credential_http_error_contracts() -> ProviderCredentialHttpErrorContracts {
    ProviderCredentialHttpErrorContracts {
        not_found: ProviderCredentialHttpErrorCase {
            status_code: 404,
            detail: "User Provider Credential not found".to_string(),
        },
    }
}

pub fn materialize_provider_credential_not_found_error() -> ProviderCredentialHttpErrorCase {
    provider_credential_http_error_contracts().not_found
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        ProviderCredentialHttpErrorContracts, materialize_provider_credential_not_found_error,
        provider_credential_http_error_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn provider_credential_http_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "provider_credential_http_error_contracts.json",
        ))
        .expect("fixture should exist");
        let contracts: ProviderCredentialHttpErrorContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(provider_credential_http_error_contracts(), contracts);
    }

    #[test]
    fn materialize_provider_credential_not_found_error_reuses_contract() {
        let contracts = provider_credential_http_error_contracts();
        assert_eq!(
            materialize_provider_credential_not_found_error(),
            contracts.not_found
        );
    }

    #[test]
    fn provider_credential_http_error_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path(
            "provider_credential_http_error_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "provider credential http error contracts should stay object-shaped"
        );
    }
}
