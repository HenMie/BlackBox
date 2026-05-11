use blackbox_provider_gateway::validation::{
    custom_validation_candidates, official_validation_candidates, validate_custom_base_url,
};
use blackbox_provider_gateway::{
    unsupported_provider_validation_result, validation_result_from_status,
};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderValidationContractCase {
    pub name: String,
    pub provider: String,
    pub api_key: String,
    pub base_url: Option<String>,
    pub mock_status: Option<u16>,
    pub ok: bool,
    pub message_equals: Option<String>,
    pub message_contains: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderValidationContracts {
    pub cases: Vec<ProviderValidationContractCase>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderValidationPlanRequest {
    pub provider: String,
    pub base_url: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderValidationProbeHeader {
    pub name: String,
    pub value: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderValidationProbeContract {
    pub url: String,
    pub header: Option<String>,
    pub prefix: String,
    pub extra_headers: Vec<ProviderValidationProbeHeader>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderValidationResultContract {
    pub ok: bool,
    pub message: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderValidationPlanResponseContract {
    pub provider: String,
    pub custom_base_url_allowed: bool,
    pub validation_error: Option<String>,
    pub probe_candidates: Vec<ProviderValidationProbeContract>,
    pub unsupported_provider_result: Option<ProviderValidationResultContract>,
}

pub fn provider_validation_contracts() -> ProviderValidationContracts {
    ProviderValidationContracts {
        cases: vec![
            ProviderValidationContractCase {
                name: "block_private_host".to_string(),
                provider: "openai".to_string(),
                api_key: "sk-test".to_string(),
                base_url: Some("https://127.0.0.1:4000/v1".to_string()),
                mock_status: None,
                ok: false,
                message_equals: None,
                message_contains: Some("private network".to_string()),
            },
            ProviderValidationContractCase {
                name: "block_non_https".to_string(),
                provider: "openai".to_string(),
                api_key: "sk-test".to_string(),
                base_url: Some("http://public.example/v1".to_string()),
                mock_status: None,
                ok: false,
                message_equals: None,
                message_contains: Some("HTTPS".to_string()),
            },
            ProviderValidationContractCase {
                name: "block_embedded_credentials".to_string(),
                provider: "openai".to_string(),
                api_key: "sk-test".to_string(),
                base_url: Some("https://user:pass@public.example/v1".to_string()),
                mock_status: None,
                ok: false,
                message_equals: None,
                message_contains: Some("embedded credentials".to_string()),
            },
            ProviderValidationContractCase {
                name: "unsupported_provider".to_string(),
                provider: "custom".to_string(),
                api_key: "sk-test".to_string(),
                base_url: None,
                mock_status: None,
                ok: true,
                message_equals: Some("Validation not supported for this provider".to_string()),
                message_contains: None,
            },
            ProviderValidationContractCase {
                name: "official_openai_401".to_string(),
                provider: "openai".to_string(),
                api_key: "sk-test".to_string(),
                base_url: None,
                mock_status: Some(401),
                ok: false,
                message_equals: Some("API key is invalid: HTTP 401".to_string()),
                message_contains: None,
            },
            ProviderValidationContractCase {
                name: "custom_openai_success".to_string(),
                provider: "openai".to_string(),
                api_key: "sk-test".to_string(),
                base_url: Some("https://public.example/v1".to_string()),
                mock_status: Some(200),
                ok: true,
                message_equals: Some("API key is valid".to_string()),
                message_contains: None,
            },
        ],
    }
}

pub fn materialize_provider_validation_plan(
    request: &ProviderValidationPlanRequest,
) -> ProviderValidationPlanResponseContract {
    let base_url = request
        .base_url
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty());

    if let Some(base_url) = base_url {
        match validate_custom_base_url(base_url) {
            Ok(()) => ProviderValidationPlanResponseContract {
                provider: request.provider.clone(),
                custom_base_url_allowed: true,
                validation_error: None,
                probe_candidates: validation_probe_contracts(custom_validation_candidates(
                    &request.provider,
                    base_url,
                )),
                unsupported_provider_result: None,
            },
            Err(err) => ProviderValidationPlanResponseContract {
                provider: request.provider.clone(),
                custom_base_url_allowed: false,
                validation_error: Some(err.to_string()),
                probe_candidates: vec![],
                unsupported_provider_result: None,
            },
        }
    } else {
        let (probe_candidates, unsupported_provider_result) =
            if let Some(candidates) = official_validation_candidates(&request.provider) {
                (validation_probe_contracts(candidates), None)
            } else {
                let (ok, message) = unsupported_provider_validation_result();
                (
                    vec![],
                    Some(ProviderValidationResultContract { ok, message }),
                )
            };

        ProviderValidationPlanResponseContract {
            provider: request.provider.clone(),
            custom_base_url_allowed: true,
            validation_error: None,
            probe_candidates,
            unsupported_provider_result,
        }
    }
}

fn validation_probe_contracts(
    probes: Vec<blackbox_provider_gateway::ValidationProbe>,
) -> Vec<ProviderValidationProbeContract> {
    probes
        .into_iter()
        .map(|probe| ProviderValidationProbeContract {
            url: probe.url,
            header: probe.header,
            prefix: probe.prefix.to_string(),
            extra_headers: probe
                .extra_headers
                .into_iter()
                .map(|(name, value)| ProviderValidationProbeHeader { name, value })
                .collect(),
        })
        .collect()
}

pub fn materialize_provider_validation_result(
    status_code: u16,
) -> ProviderValidationResultContract {
    let (ok, message) = validation_result_from_status(status_code);
    ProviderValidationResultContract { ok, message }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{
        ProviderValidationContracts, ProviderValidationPlanRequest,
        materialize_provider_validation_plan, materialize_provider_validation_result,
        provider_validation_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn provider_validation_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("provider_validation_contracts.json"))
            .expect("fixture should exist");
        let contracts: ProviderValidationContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(provider_validation_contracts(), contracts);
    }

    #[test]
    fn validation_plan_blocks_private_network_custom_base_url() {
        let response = materialize_provider_validation_plan(&ProviderValidationPlanRequest {
            provider: "openai".to_string(),
            base_url: Some("https://127.0.0.1:4000/v1".to_string()),
        });

        assert!(!response.custom_base_url_allowed);
        assert_eq!(
            response.validation_error.as_deref(),
            Some("Custom base_url validation blocks localhost and private network targets")
        );
        assert!(response.probe_candidates.is_empty());
        assert!(response.unsupported_provider_result.is_none());
    }

    #[test]
    fn validation_plan_builds_provider_specific_probe_candidates() {
        let response = materialize_provider_validation_plan(&ProviderValidationPlanRequest {
            provider: "claude".to_string(),
            base_url: Some("https://api.anthropic-proxy.example/v1".to_string()),
        });

        assert!(response.custom_base_url_allowed);
        assert!(response.validation_error.is_none());
        assert_eq!(response.probe_candidates.len(), 2);
        assert_eq!(
            response.probe_candidates[0].header.as_deref(),
            Some("x-api-key")
        );
        assert_eq!(
            response.probe_candidates[0].extra_headers[0].name,
            "anthropic-version"
        );
    }

    #[test]
    fn validation_plan_materializes_unsupported_provider_without_custom_base_url() {
        let response = materialize_provider_validation_plan(&ProviderValidationPlanRequest {
            provider: "custom".to_string(),
            base_url: None,
        });

        assert!(response.custom_base_url_allowed);
        assert!(response.probe_candidates.is_empty());
        assert_eq!(
            response.unsupported_provider_result,
            Some(super::ProviderValidationResultContract {
                ok: true,
                message: "Validation not supported for this provider".to_string(),
            })
        );
    }

    #[test]
    fn validation_plan_builds_official_provider_probe_without_custom_base_url() {
        let response = materialize_provider_validation_plan(&ProviderValidationPlanRequest {
            provider: "openai".to_string(),
            base_url: None,
        });

        assert!(response.custom_base_url_allowed);
        assert!(response.validation_error.is_none());
        assert_eq!(response.probe_candidates.len(), 1);
        assert_eq!(
            response.probe_candidates[0].url,
            "https://api.openai.com/v1/models"
        );
        assert_eq!(
            response.probe_candidates[0].header.as_deref(),
            Some("Authorization")
        );
        assert!(response.unsupported_provider_result.is_none());
    }

    #[test]
    fn validation_result_matches_success_and_failure_contracts() {
        let success = serde_json::to_value(materialize_provider_validation_result(200))
            .expect("success should serialize");
        assert_eq!(
            success,
            serde_json::json!({
                "ok": true,
                "message": "API key is valid"
            })
        );

        let unauthorized = serde_json::to_value(materialize_provider_validation_result(401))
            .expect("failure should serialize");
        assert_eq!(
            unauthorized,
            serde_json::json!({
                "ok": false,
                "message": "API key is invalid: HTTP 401"
            })
        );
    }
}
