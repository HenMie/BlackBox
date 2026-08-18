use blackbox_provider_gateway::model_policy::ensure_task_capability;
use blackbox_provider_gateway::{normalize_base_url, resolve_adapter_kind};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderModelPolicyNormalizeCase {
    pub name: String,
    pub provider: String,
    pub raw_url: Option<String>,
    pub expected: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderModelPolicyAdapterCase {
    pub name: String,
    pub provider: String,
    pub base_url: Option<String>,
    pub openai_compat_litellm_enabled: bool,
    pub expected: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderModelPolicyContracts {
    pub normalize_cases: Vec<ProviderModelPolicyNormalizeCase>,
    pub adapter_cases: Vec<ProviderModelPolicyAdapterCase>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderModelPolicyLookupRequest {
    pub provider: String,
    pub base_url: Option<String>,
    pub openai_compat_litellm_enabled: bool,
    pub task_type: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderModelPolicyLookupResponseContract {
    pub provider: String,
    pub normalized_base_url: Option<String>,
    pub adapter_kind: Option<String>,
    pub adapter_error: Option<String>,
    pub capability_allowed: bool,
    pub capability_error: Option<String>,
}

pub fn provider_model_policy_contracts() -> ProviderModelPolicyContracts {
    ProviderModelPolicyContracts {
        normalize_cases: vec![
            ProviderModelPolicyNormalizeCase {
                name: "empty_openai_url".to_string(),
                provider: "openai".to_string(),
                raw_url: None,
                expected: None,
            },
            ProviderModelPolicyNormalizeCase {
                name: "official_openai_suffix".to_string(),
                provider: "openai".to_string(),
                raw_url: Some("https://api.openai.com".to_string()),
                expected: Some("https://api.openai.com/v1".to_string()),
            },
            ProviderModelPolicyNormalizeCase {
                name: "compat_openai_suffix".to_string(),
                provider: "openai".to_string(),
                raw_url: Some("https://api.deepseek.com".to_string()),
                expected: Some("https://api.deepseek.com/v1".to_string()),
            },
            ProviderModelPolicyNormalizeCase {
                name: "gemini_suffix".to_string(),
                provider: "gemini".to_string(),
                raw_url: Some("https://generativelanguage.googleapis.com".to_string()),
                expected: Some(
                    "https://generativelanguage.googleapis.com/v1beta/models".to_string(),
                ),
            },
        ],
        adapter_cases: vec![
            ProviderModelPolicyAdapterCase {
                name: "official_openai_without_base_url".to_string(),
                provider: "openai".to_string(),
                base_url: None,
                openai_compat_litellm_enabled: false,
                expected: "official_openai".to_string(),
            },
            ProviderModelPolicyAdapterCase {
                name: "official_openai_public_base_url".to_string(),
                provider: "openai".to_string(),
                base_url: Some("https://api.openai.com/v1".to_string()),
                openai_compat_litellm_enabled: true,
                expected: "official_openai".to_string(),
            },
            ProviderModelPolicyAdapterCase {
                name: "openai_compat_default".to_string(),
                provider: "openai".to_string(),
                base_url: Some("https://api.deepseek.com/v1".to_string()),
                openai_compat_litellm_enabled: false,
                expected: "openai_compat".to_string(),
            },
            ProviderModelPolicyAdapterCase {
                name: "openai_compat_litellm_enabled".to_string(),
                provider: "openai".to_string(),
                base_url: Some("https://api.deepseek.com/v1".to_string()),
                openai_compat_litellm_enabled: true,
                expected: "openai_compat_litellm".to_string(),
            },
            ProviderModelPolicyAdapterCase {
                name: "gemini_default".to_string(),
                provider: "gemini".to_string(),
                base_url: None,
                openai_compat_litellm_enabled: false,
                expected: "gemini".to_string(),
            },
            ProviderModelPolicyAdapterCase {
                name: "claude_default".to_string(),
                provider: "claude".to_string(),
                base_url: None,
                openai_compat_litellm_enabled: false,
                expected: "claude".to_string(),
            },
            ProviderModelPolicyAdapterCase {
                name: "novelai_default".to_string(),
                provider: "novelai".to_string(),
                base_url: None,
                openai_compat_litellm_enabled: false,
                expected: "novelai".to_string(),
            },
        ],
    }
}

pub fn materialize_provider_model_policy_lookup(
    request: &ProviderModelPolicyLookupRequest,
) -> ProviderModelPolicyLookupResponseContract {
    let normalized_base_url = normalize_base_url(&request.provider, request.base_url.as_deref());
    let adapter_result = resolve_adapter_kind(
        &request.provider,
        normalized_base_url.as_deref(),
        request.openai_compat_litellm_enabled,
    );
    let (adapter_kind, adapter_error) = match adapter_result {
        Ok(kind) => (Some(kind.as_str().to_string()), None),
        Err(err) => (None, Some(err.to_string())),
    };

    let (capability_allowed, capability_error) = match request.task_type.as_deref() {
        Some(task_type) => match ensure_task_capability(&request.provider, task_type) {
            Ok(()) => (true, None),
            Err(err) => (false, Some(err.to_string())),
        },
        None => (true, None),
    };

    ProviderModelPolicyLookupResponseContract {
        provider: request.provider.clone(),
        normalized_base_url,
        adapter_kind,
        adapter_error,
        capability_allowed,
        capability_error,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{
        ProviderModelPolicyContracts, ProviderModelPolicyLookupRequest,
        materialize_provider_model_policy_lookup, provider_model_policy_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn provider_model_policy_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("provider_model_policy_contracts.json"))
            .expect("fixture should exist");
        let contracts: ProviderModelPolicyContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(provider_model_policy_contracts(), contracts);
    }

    #[test]
    fn model_policy_lookup_normalizes_and_resolves_adapter_kind() {
        let response =
            materialize_provider_model_policy_lookup(&ProviderModelPolicyLookupRequest {
                provider: "openai".to_string(),
                base_url: Some("https://api.deepseek.com".to_string()),
                openai_compat_litellm_enabled: true,
                task_type: Some("main_chat".to_string()),
            });

        assert_eq!(
            response.normalized_base_url.as_deref(),
            Some("https://api.deepseek.com/v1")
        );
        assert_eq!(
            response.adapter_kind.as_deref(),
            Some("openai_compat_litellm")
        );
        assert!(response.adapter_error.is_none());
        assert!(response.capability_allowed);
        assert!(response.capability_error.is_none());
    }

    #[test]
    fn model_policy_lookup_reports_capability_errors() {
        let response =
            materialize_provider_model_policy_lookup(&ProviderModelPolicyLookupRequest {
                provider: "novelai".to_string(),
                base_url: None,
                openai_compat_litellm_enabled: false,
                task_type: Some("main_chat".to_string()),
            });

        assert_eq!(response.adapter_kind.as_deref(), Some("novelai"));
        assert!(!response.capability_allowed);
        assert_eq!(
            response.capability_error.as_deref(),
            Some("invalid input: Provider 'novelai' only supports image_generation, not main_chat")
        );
    }
}
