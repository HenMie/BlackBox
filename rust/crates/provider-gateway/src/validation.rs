use std::{
    net::{IpAddr, Ipv4Addr, Ipv6Addr},
    time::Duration,
};

use thiserror::Error;
use url::Url;

const VALIDATION_CONNECT_TIMEOUT: Duration = Duration::from_secs(10);
const VALIDATION_REQUEST_TIMEOUT: Duration = Duration::from_secs(15);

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
        || ip.to_ipv4_mapped().is_some_and(is_forbidden_ipv4)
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
    if normalized.is_empty()
        || normalized == "localhost"
        || normalized.ends_with(".localhost")
        || normalized.ends_with(".local")
    {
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
            url: format!("{base}/models"),
            header: Some("x-goog-api-key".to_string()),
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
            url: "https://generativelanguage.googleapis.com/v1beta/models".to_string(),
            header: Some("x-goog-api-key".to_string()),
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

fn validation_http_client_builder() -> reqwest::ClientBuilder {
    reqwest::Client::builder()
        .connect_timeout(VALIDATION_CONNECT_TIMEOUT)
        .timeout(VALIDATION_REQUEST_TIMEOUT)
        .redirect(reqwest::redirect::Policy::none())
}

fn sanitize_validation_transport_error(err: reqwest::Error, api_key: &str) -> String {
    let sanitized = err.without_url().to_string();
    if api_key.is_empty() {
        sanitized
    } else {
        sanitized.replace(api_key, "[redacted]")
    }
}

async fn probe_validation_candidate(
    client: &reqwest::Client,
    probe: &ValidationProbe,
    api_key: &str,
) -> (bool, String) {
    let mut request = client.get(&probe.url);
    if let Some(header) = probe.header.as_deref() {
        request = request.header(header, format!("{}{api_key}", probe.prefix));
    }
    for (name, value) in &probe.extra_headers {
        request = request.header(name, value);
    }
    let response = match request.send().await {
        Ok(response) => response,
        Err(err) => {
            return (
                false,
                format!(
                    "Connection error: {}",
                    sanitize_validation_transport_error(err, api_key)
                ),
            );
        }
    };
    validation_result_from_status(response.status().as_u16())
}

pub async fn validate_provider_api_key(
    provider: &str,
    api_key: &str,
    base_url: Option<&str>,
) -> (bool, String) {
    let candidates =
        if let Some(base_url) = base_url.map(str::trim).filter(|value| !value.is_empty()) {
            if let Err(err) = validate_custom_base_url(base_url) {
                return (false, err.to_string());
            }
            custom_validation_candidates(provider, base_url)
        } else if let Some(candidates) = official_validation_candidates(provider) {
            candidates
        } else {
            return unsupported_provider_validation_result();
        };

    let client = match validation_http_client_builder().build() {
        Ok(client) => client,
        Err(err) => {
            return (
                false,
                format!(
                    "Connection error: {}",
                    sanitize_validation_transport_error(err, api_key)
                ),
            );
        }
    };

    let mut first_error: Option<(bool, String)> = None;
    for candidate in candidates {
        let result = probe_validation_candidate(&client, &candidate, api_key).await;
        if result.0 {
            return result;
        }
        if first_error.is_none() {
            first_error = Some(result);
        }
    }

    first_error.unwrap_or_else(|| {
        (
            false,
            "Validation failed: no provider probe candidates".to_string(),
        )
    })
}

#[cfg(test)]
mod tests {
    use std::{
        fs,
        path::PathBuf,
        sync::{
            Arc,
            atomic::{AtomicUsize, Ordering},
        },
    };

    use serde_json::Value;
    use tokio::{
        io::{AsyncReadExt, AsyncWriteExt},
        net::TcpListener,
    };

    use super::{
        ValidationError, ValidationProbe, custom_validation_candidates,
        official_validation_candidates, probe_validation_candidate,
        unsupported_provider_validation_result, validate_custom_base_url,
        validate_provider_api_key, validation_http_client_builder, validation_result_from_status,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../fixtures")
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
    fn blocks_ipv4_mapped_ipv6_and_local_domain_suffixes() {
        for url in [
            "https://[::ffff:127.0.0.1]/v1",
            "https://[::ffff:10.0.0.1]/v1",
            "https://[::ffff:169.254.169.254]/v1",
            "https://foo.localhost/v1",
            "https://FOO.LOCALHOST./v1",
            "https://printer.local/v1",
            "https://PRINTER.LOCAL./v1",
        ] {
            assert_eq!(
                validate_custom_base_url(url),
                Err(ValidationError::ForbiddenHost),
                "expected forbidden host for {url}"
            );
        }
        assert!(validate_custom_base_url("https://public.example.com/v1").is_ok());
    }

    #[test]
    fn builds_provider_specific_probe_candidates() {
        let claude = custom_validation_candidates("claude", "https://api.anthropic.com/v1");
        assert_eq!(claude[0].header.as_deref(), Some("x-api-key"));
        let gemini = custom_validation_candidates(
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta",
        );
        assert!(gemini.iter().any(|item| {
            item.header.as_deref() == Some("x-goog-api-key")
                && item.prefix.is_empty()
                && item.url == "https://generativelanguage.googleapis.com/v1beta/models"
        }));
        assert!(
            gemini
                .iter()
                .all(|item| !item.url.contains("?key=") && !item.url.contains("{key}"))
        );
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
        assert_eq!(
            gemini[0].url,
            "https://generativelanguage.googleapis.com/v1beta/models"
        );
        assert_eq!(gemini[0].header.as_deref(), Some("x-goog-api-key"));
        assert!(gemini[0].prefix.is_empty());
        assert!(!gemini[0].url.contains("?key="));

        assert!(official_validation_candidates("custom").is_none());
    }

    #[tokio::test]
    async fn gemini_probe_sends_api_key_via_header_without_query_string() {
        let listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind local listener");
        let addr = listener.local_addr().expect("listener addr");
        let server = tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.expect("accept probe");
            let mut buf = [0u8; 4096];
            let n = socket.read(&mut buf).await.expect("read request");
            let raw = String::from_utf8_lossy(&buf[..n]).into_owned();
            socket
                .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}")
                .await
                .expect("write response");
            raw
        });

        let candidates = custom_validation_candidates("gemini", &format!("http://{addr}/v1beta"));
        let gemini_probe = candidates
            .into_iter()
            .find(|probe| probe.header.as_deref() == Some("x-goog-api-key"))
            .expect("gemini x-goog-api-key probe should exist");
        let client = validation_http_client_builder()
            .no_proxy()
            .build()
            .expect("validation client");
        let sentinel_key = "gemini-sentinel-secret-98765";
        let (ok, message) = probe_validation_candidate(&client, &gemini_probe, sentinel_key).await;

        assert!(ok, "probe should succeed: {message}");
        let raw_request = server.await.expect("server join");
        let request_line = raw_request.lines().next().unwrap_or_default();
        assert_eq!(request_line, "GET /v1beta/models HTTP/1.1");
        assert!(
            !request_line.contains("?key=") && !request_line.contains(sentinel_key),
            "API key must never appear in request URL: {request_line}"
        );
        assert!(
            raw_request
                .to_ascii_lowercase()
                .contains(&format!("x-goog-api-key: {sentinel_key}")),
            "expected x-goog-api-key header in request: {raw_request}"
        );
    }

    #[tokio::test]
    async fn validation_probe_blocks_redirects_and_redacts_connection_errors() {
        let target_hits = Arc::new(AtomicUsize::new(0));
        let target_listener = TcpListener::bind("127.0.0.1:0").await.expect("bind target");
        let target_addr = target_listener.local_addr().expect("target addr");
        let target_hits_clone = Arc::clone(&target_hits);
        let target_task = tokio::spawn(async move {
            if let Ok((mut socket, _)) = target_listener.accept().await {
                target_hits_clone.fetch_add(1, Ordering::SeqCst);
                let _ = socket
                    .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                    .await;
            }
        });

        let redirect_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind redirect");
        let redirect_addr = redirect_listener.local_addr().expect("redirect addr");
        let redirect_task = tokio::spawn(async move {
            let (mut socket, _) = redirect_listener.accept().await.expect("accept redirect");
            let mut buf = [0u8; 2048];
            let _ = socket.read(&mut buf).await;
            let response = format!(
                "HTTP/1.1 307 Temporary Redirect\r\nLocation: http://{target_addr}/internal\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
            );
            socket
                .write_all(response.as_bytes())
                .await
                .expect("write redirect");
        });

        let client = validation_http_client_builder()
            .no_proxy()
            .build()
            .expect("validation client");
        let redirect_probe = ValidationProbe {
            url: format!("http://{redirect_addr}/models"),
            header: Some("x-goog-api-key".to_string()),
            prefix: "",
            extra_headers: Vec::new(),
        };
        let (ok, message) =
            probe_validation_candidate(&client, &redirect_probe, "sentinel-key-redirect").await;
        redirect_task.await.expect("redirect task");
        target_task.abort();

        assert!(!ok);
        assert_eq!(message, "Validation failed: HTTP 307");
        assert_eq!(
            target_hits.load(Ordering::SeqCst),
            0,
            "validation client must never follow redirects"
        );

        let closed_listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind ephemeral port");
        let closed_addr = closed_listener.local_addr().expect("closed addr");
        drop(closed_listener);

        let sentinel_key = "gemini-sentinel-secret-leak-check";
        let failing_probe = ValidationProbe {
            url: format!("http://{closed_addr}/v1beta/models?key={sentinel_key}&extra=query-leak"),
            header: Some("x-goog-api-key".to_string()),
            prefix: "",
            extra_headers: Vec::new(),
        };
        let (ok, message) = probe_validation_candidate(&client, &failing_probe, sentinel_key).await;

        assert!(!ok);
        assert!(
            message.starts_with("Connection error:"),
            "unexpected error message: {message}"
        );
        assert!(
            !message.contains(sentinel_key),
            "connection error leaked API key: {message}"
        );
        assert!(
            !message.contains("query-leak") && !message.contains("?key="),
            "connection error leaked URL query string: {message}"
        );
    }

    #[tokio::test]
    async fn validates_unsupported_provider_without_network_probe() {
        let (is_valid, message) = validate_provider_api_key("custom", "sk-test", None).await;

        assert!(is_valid);
        assert_eq!(message, "Validation not supported for this provider");
    }

    #[tokio::test]
    async fn validates_custom_base_url_security_before_network_probe() {
        let (is_valid, message) =
            validate_provider_api_key("openai", "sk-test", Some("https://127.0.0.1:4000/v1")).await;

        assert!(!is_valid);
        assert_eq!(
            message,
            "Custom base_url validation blocks localhost and private network targets"
        );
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
