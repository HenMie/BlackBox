use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderCredentialReadResponseContract {
    pub id: String,
    pub created_at: String,
    pub updated_at: String,
    pub provider: String,
    pub key_hint: Option<String>,
    pub is_valid: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderCredentialReadContracts {
    pub list_response: Vec<ProviderCredentialReadResponseContract>,
    pub detail_response: ProviderCredentialReadResponseContract,
}

pub fn provider_credential_read_contracts() -> ProviderCredentialReadContracts {
    let detail_response = ProviderCredentialReadResponseContract {
        id: "00000000-0000-0000-0000-000000000030".to_string(),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        provider: "openai".to_string(),
        key_hint: Some("sk-a...7890".to_string()),
        is_valid: true,
    };

    ProviderCredentialReadContracts {
        list_response: vec![detail_response.clone()],
        detail_response,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{ProviderCredentialReadContracts, provider_credential_read_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn provider_credential_read_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("provider_credential_read_contracts.json"))
            .expect("fixture should exist");
        let contracts: ProviderCredentialReadContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(provider_credential_read_contracts(), contracts);
    }

    #[test]
    fn provider_credential_read_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("provider_credential_read_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "provider credential read contracts should stay object-shaped"
        );
    }
}
