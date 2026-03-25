use std::net::IpAddr;

use thiserror::Error;
use url::Url;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ValidationProbe {
    pub url: String,
    pub header: Option<String>,
    pub prefix: &'static str,
    pub extra_headers: Vec<(String, String)>,
}

#[derive(Debug, Error, PartialEq, Eq)]
pub enum ValidationError {
    #[error("Custom base_url validation requires an HTTPS URL")]
    NonHttps,
    #[error("Custom base_url validation requires a hostname")]
    MissingHostname,
    #[error("Custom base_url validation blocks localhost and private network targets")]
    ForbiddenHost,
    #[error("Custom base_url validation does not allow embedded credentials")]
    EmbeddedCredentials,
}

fn is_forbidden_host(host: &str) -> bool {
    let normalized = host.trim().trim_end_matches('.').to_ascii_lowercase();
    if normalized.is_empty() || normalized == "localhost" {
        return true;
    }
    match normalized.parse::<IpAddr>() {
        Ok(IpAddr::V4(ip)) => !(ip.is_global()),
        Ok(IpAddr::V6(ip)) => !(ip.is_global()),
        Err(_) => false,
    }
}

pub fn validate_custom_base_url(base_url: &str) -> Result<(), ValidationError> {
    let parsed = Url::parse(base_url.trim()).map_err(|_| ValidationError::NonHttps)?;
    if parsed.scheme() != "https" {
        return Err(ValidationError::NonHttps);
    }
    let host = parsed.host_str().ok_or(ValidationError::MissingHostname)?;
    if is_forbidden_host(host) {
        return Err(ValidationError::ForbiddenHost);
    }
    if !parsed.username().is_empty() || parsed.password().is_some() {
        return Err(ValidationError::EmbeddedCredentials);
    }
    Ok(())
}

pub fn custom_validation_candidates(provider: &str, base_url: &str) -> Vec<ValidationProbe> {
    let base = base_url.trim().trim_end_matches('/');
    if base.is_empty() {
        return Vec::new();
    }
    let mut candidates = vec![ValidationProbe {
        url: format!("{base}/models"),
        header: Some("Authorization".to_string()),
        prefix: "Bearer ",
        extra_headers: Vec::new(),
    }];

    match provider {
        "claude" => candidates.insert(
            0,
            ValidationProbe {
                url: format!("{base}/models"),
                header: Some("x-api-key".to_string()),
                prefix: "",
                extra_headers: vec![("anthropic-version".to_string(), "2023-06-01".to_string())],
            },
        ),
        "novelai" => candidates.insert(
            0,
            ValidationProbe {
                url: format!("{base}/user/information"),
                header: Some("Authorization".to_string()),
                prefix: "Bearer ",
                extra_headers: Vec::new(),
            },
        ),
        "gemini" => candidates.push(ValidationProbe {
            url: format!("{base}/models?key={{key}}"),
            header: None,
            prefix: "",
            extra_headers: Vec::new(),
        }),
        _ => {}
    }

    candidates
}

#[cfg(test)]
mod tests {
    use super::{custom_validation_candidates, validate_custom_base_url, ValidationError};

    #[test]
    fn blocks_private_network_and_non_https_base_urls() {
        assert_eq!(
            validate_custom_base_url("https://127.0.0.1:4000/v1"),
            Err(ValidationError::ForbiddenHost)
        );
        assert_eq!(
            validate_custom_base_url("http://public.example/v1"),
            Err(ValidationError::NonHttps)
        );
    }

    #[test]
    fn rejects_embedded_credentials() {
        assert_eq!(
            validate_custom_base_url("https://user:pass@example.com/v1"),
            Err(ValidationError::EmbeddedCredentials)
        );
    }

    #[test]
    fn builds_provider_specific_probe_candidates() {
        let claude = custom_validation_candidates("claude", "https://api.anthropic.com/v1");
        assert_eq!(claude[0].header.as_deref(), Some("x-api-key"));
        let gemini = custom_validation_candidates("gemini", "https://generativelanguage.googleapis.com/v1beta");
        assert!(gemini.iter().any(|item| item.url.contains("?key={key}")));
    }
}
