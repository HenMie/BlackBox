use blackbox_runtime_kernel::DomainError;
use thiserror::Error;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AdapterKind {
    OfficialOpenAi,
    OpenAiResponses,
    OpenAiCompat,
    OpenAiCompatLiteLlm,
    Gemini,
    Claude,
    NovelAi,
}

impl AdapterKind {
    pub const ALL: [Self; 7] = [
        Self::OfficialOpenAi,
        Self::OpenAiResponses,
        Self::OpenAiCompat,
        Self::OpenAiCompatLiteLlm,
        Self::Gemini,
        Self::Claude,
        Self::NovelAi,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::OfficialOpenAi => "official_openai",
            Self::OpenAiResponses => "openai_responses",
            Self::OpenAiCompat => "openai_compat",
            Self::OpenAiCompatLiteLlm => "openai_compat_litellm",
            Self::Gemini => "gemini",
            Self::Claude => "claude",
            Self::NovelAi => "novelai",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Pricing {
    pub input_price_per_million: f64,
    pub cache_write_input_price_per_million: f64,
    pub cache_read_input_price_per_million: f64,
    pub output_price_per_million: f64,
}

#[derive(Debug, Error)]
pub enum ModelPolicyError {
    #[error(transparent)]
    Domain(#[from] DomainError),
}

const IMAGE_ONLY_PROVIDERS: &[&str] = &["novelai"];

pub fn normalize_base_url(provider: &str, raw_url: Option<&str>) -> Option<String> {
    let raw = raw_url?.trim();
    if raw.is_empty() {
        return None;
    }
    let mut url = raw.trim_end_matches('/').to_string();
    let suffix = match provider {
        "openai" => Some("/v1"),
        "gemini" => Some("/v1beta/models"),
        _ => None,
    };
    if let Some(suffix) = suffix
        && !url.ends_with(suffix)
    {
        url.push_str(suffix);
    }
    Some(url)
}

pub fn resolve_adapter_kind(
    provider: &str,
    base_url: Option<&str>,
    openai_compat_litellm_enabled: bool,
) -> Result<AdapterKind, ModelPolicyError> {
    let normalized = base_url.map(|s| s.to_ascii_lowercase());
    let adapter = match provider {
        "openai" => match normalized.as_deref() {
            None => AdapterKind::OfficialOpenAi,
            Some(url) if url.contains("api.openai.com") => AdapterKind::OfficialOpenAi,
            Some(_) if openai_compat_litellm_enabled => AdapterKind::OpenAiCompatLiteLlm,
            Some(_) => AdapterKind::OpenAiCompat,
        },
        "gemini" => AdapterKind::Gemini,
        "claude" => AdapterKind::Claude,
        "novelai" => AdapterKind::NovelAi,
        other => return Err(DomainError::UnsupportedProvider(other.to_string()).into()),
    };
    Ok(adapter)
}

pub fn resolve_configured_adapter_kind(
    provider: &str,
    adapter_kind: Option<&str>,
    base_url: Option<&str>,
    openai_compat_litellm_enabled: bool,
) -> Result<AdapterKind, ModelPolicyError> {
    let Some(adapter_kind) = adapter_kind else {
        return resolve_adapter_kind(provider, base_url, openai_compat_litellm_enabled);
    };
    match adapter_kind {
        "openai" => resolve_adapter_kind("openai", base_url, openai_compat_litellm_enabled),
        "openai_compat" => Ok(AdapterKind::OpenAiCompat),
        "openai_responses" => Ok(AdapterKind::OpenAiResponses),
        "openai_compat_litellm" => Ok(AdapterKind::OpenAiCompatLiteLlm),
        "gemini" => Ok(AdapterKind::Gemini),
        "claude" => Ok(AdapterKind::Claude),
        "novelai" => Ok(AdapterKind::NovelAi),
        other => Err(DomainError::UnsupportedProvider(other.to_string()).into()),
    }
}

pub fn ensure_task_capability(provider: &str, task_type: &str) -> Result<(), ModelPolicyError> {
    if IMAGE_ONLY_PROVIDERS.contains(&provider) && task_type != "image_generation" {
        return Err(DomainError::InvalidInput(format!(
            "Provider '{provider}' only supports image_generation, not {task_type}"
        ))
        .into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{AdapterKind, ensure_task_capability, normalize_base_url, resolve_adapter_kind};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../fixtures")
            .join(file_name)
    }

    #[test]
    fn normalize_openai_and_gemini_base_urls() {
        assert_eq!(
            normalize_base_url("openai", Some("https://api.deepseek.com")),
            Some("https://api.deepseek.com/v1".to_string())
        );
        assert_eq!(
            normalize_base_url("gemini", Some("https://generativelanguage.googleapis.com")),
            Some("https://generativelanguage.googleapis.com/v1beta/models".to_string())
        );
    }

    #[test]
    fn resolve_openai_official_and_compat_variants() {
        assert_eq!(
            resolve_adapter_kind("openai", None, false).expect("resolve should succeed"),
            AdapterKind::OfficialOpenAi
        );
        assert_eq!(
            resolve_adapter_kind("openai", Some("https://api.deepseek.com/v1"), false)
                .expect("resolve should succeed"),
            AdapterKind::OpenAiCompat
        );
        assert_eq!(
            resolve_adapter_kind("openai", Some("https://api.deepseek.com/v1"), true)
                .expect("resolve should succeed"),
            AdapterKind::OpenAiCompatLiteLlm
        );
    }

    #[test]
    fn reject_non_image_task_for_novelai() {
        assert!(ensure_task_capability("novelai", "main_chat").is_err());
    }

    #[test]
    fn provider_model_policy_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("provider_model_policy_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        for case in json["normalize_cases"]
            .as_array()
            .expect("normalize_cases should be an array")
        {
            let provider = case["provider"]
                .as_str()
                .expect("provider should be string");
            let raw_url = case["raw_url"].as_str();
            let expected = case["expected"].as_str().map(str::to_owned);
            let actual = normalize_base_url(provider, raw_url);
            assert_eq!(
                actual,
                expected,
                "normalize mismatch for {}",
                case["name"].as_str().unwrap_or("unknown")
            );
        }

        for case in json["adapter_cases"]
            .as_array()
            .expect("adapter_cases should be an array")
        {
            let provider = case["provider"]
                .as_str()
                .expect("provider should be string");
            let base_url = case["base_url"].as_str();
            let litellm_enabled = case["openai_compat_litellm_enabled"]
                .as_bool()
                .expect("flag should be bool");
            let expected = case["expected"]
                .as_str()
                .expect("expected should be string");
            let actual = resolve_adapter_kind(provider, base_url, litellm_enabled)
                .expect("adapter resolution should succeed");
            assert_eq!(
                actual.as_str(),
                expected,
                "adapter mismatch for {}",
                case["name"].as_str().unwrap_or("unknown")
            );
        }
    }
}
