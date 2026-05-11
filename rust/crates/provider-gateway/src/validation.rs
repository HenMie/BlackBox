use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};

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

pub fn validation_result_from_status(status: u16) -> (bool, String) {
    if status == 200 {
        return (true, "API key is valid".to_string());
    }
    if matches!(status, 401 | 403) {
        return (false, format!("API key is invalid: HTTP {status}"));
    }
    (false, format!("Validation failed: HTTP {status}"))
}

pub fn unsupported_provider_validation_result() -> (bool, String) {
    (
        true,
        "Validation not supported for this provider".to_string(),
    )
}

fn is_forbidden_ipv4(ip: Ipv4Addr) -> bool {
    ip.is_private()
        || ip.is_loopback()
        || ip.is_link_local()
        || ip.is_multicast()
        || ip.is_unspecified()
        || ip.octets() == [255, 255, 255, 255]
        || matches!(
            ip.octets(),
            [192, 0, 2, _] | [198, 51, 100, _] | [203, 0, 113, _]
        )
        || matches!(ip.octets(), [100, b, _, _] if (64..=127).contains(&b))
        || matches!(ip.octets(), [240..=255, _, _, _])
}

fn is_forbidden_ipv6(ip: Ipv6Addr) -> bool {
    let segments = ip.segments();
    ip.is_loopback()
        || ip.is_unspecified()
        || ip.is_multicast()
        || (segments[0] & 0xfe00) == 0xfc00
        || (segments[0] & 0xffc0) == 0xfe80
        || (segments[0] == 0x2001 && segments[1] == 0x0db8)
}

fn is_forbidden_host(host: &str) -> bool {
    let normalized = host
        .trim()
        .trim_end_matches('.')
        .trim_start_matches('[')
        .trim_end_matches(']')
        .to_ascii_lowercase();
    if normalized.is_empty() || normalized == "localhost" {
        return true;
    }
    match normalized.parse::<IpAddr>() {
        Ok(IpAddr::V4(ip)) => is_forbidden_ipv4(ip),
        Ok(IpAddr::V6(ip)) => is_forbidden_ipv6(ip),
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

pub fn official_validation_candidates(provider: &str) -> Option<Vec<ValidationProbe>> {
    match provider {
        "openai" => Some(vec![ValidationProbe {
            url: "https://api.openai.com/v1/models".to_string(),
            header: Some("Authorization".to_string()),
            prefix: "Bearer ",
            extra_headers: Vec::new(),
        }]),
        "claude" => Some(vec![ValidationProbe {
            url: "https://api.anthropic.com/v1/models".to_string(),
            header: Some("x-api-key".to_string()),
            prefix: "",
            extra_headers: vec![("anthropic-version".to_string(), "2023-06-01".to_string())],
        }]),
        "gemini" => Some(vec![ValidationProbe {
            url: "https://generativelanguage.googleapis.com/v1beta/models?key={key}".to_string(),
            header: None,
            prefix: "",
            extra_headers: Vec::new(),
        }]),
        "novelai" => Some(vec![ValidationProbe {
            url: "https://api.novelai.net/user/information".to_string(),
            header: Some("Authorization".to_string()),
            prefix: "Bearer ",
            extra_headers: Vec::new(),
        }]),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        ValidationError, custom_validation_candidates, official_validation_candidates,
        unsupported_provider_validation_result, validate_custom_base_url,
        validation_result_from_status,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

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
    fn blocks_ipv6_local_and_embedded_credentials() {
        assert_eq!(
            validate_custom_base_url("https://[::1]/v1"),
            Err(ValidationError::ForbiddenHost)
        );
        assert_eq!(
            validate_custom_base_url("https://user:pass@example.com/v1"),
            Err(ValidationError::EmbeddedCredentials)
        );
    }

    #[test]
    fn builds_provider_specific_probe_candidates() {
        let claude = custom_validation_candidates("claude", "https://api.anthropic.com/v1");
        assert_eq!(claude[0].header.as_deref(), Some("x-api-key"));
        let gemini = custom_validation_candidates(
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta",
        );
        assert!(gemini.iter().any(|item| item.url.contains("?key={key}")));
    }

    #[test]
    fn builds_official_provider_probe_candidates() {
        let openai = official_validation_candidates("openai").expect("openai is supported");
        assert_eq!(openai[0].url, "https://api.openai.com/v1/models");
        assert_eq!(openai[0].header.as_deref(), Some("Authorization"));

        let claude = official_validation_candidates("claude").expect("claude is supported");
        assert_eq!(claude[0].header.as_deref(), Some("x-api-key"));
        assert_eq!(claude[0].extra_headers[0].0, "anthropic-version");

        let gemini = official_validation_candidates("gemini").expect("gemini is supported");
        assert!(gemini[0].url.contains("?key={key}"));

        assert!(official_validation_candidates("custom").is_none());
    }

    #[test]
    fn provider_validation_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("provider_validation_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let cases = json["cases"].as_array().expect("cases should be an array");

        for case in cases {
            let provider = case["provider"]
                .as_str()
                .expect("provider should be a string");
            let expected_ok = case["ok"].as_bool().expect("ok should be boolean");

            let (actual_ok, actual_message) = if let Some(base_url) = case["base_url"].as_str() {
                match validate_custom_base_url(base_url) {
                    Ok(()) => {
                        let status = case["mock_status"]
                            .as_u64()
                            .expect("successful custom cases should define mock_status")
                            as u16;
                        let candidates = custom_validation_candidates(provider, base_url);
                        assert!(
                            !candidates.is_empty(),
                            "custom validation should build probes for {provider}"
                        );
                        validation_result_from_status(status)
                    }
                    Err(err) => (false, err.to_string()),
                }
            } else if let Some(status) = case["mock_status"].as_u64() {
                validation_result_from_status(status as u16)
            } else {
                unsupported_provider_validation_result()
            };

            assert_eq!(
                actual_ok,
                expected_ok,
                "provider fixture status mismatch for {}",
                case["name"].as_str().unwrap_or("unknown")
            );
            if let Some(expected) = case["message_equals"].as_str() {
                assert_eq!(actual_message, expected);
            }
            if let Some(expected) = case["message_contains"].as_str() {
                assert!(
                    actual_message.contains(expected),
                    "expected '{actual_message}' to contain '{expected}'"
                );
            }
        }
    }
}
