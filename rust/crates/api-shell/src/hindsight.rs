use std::{sync::Arc, time::Duration};

use async_trait::async_trait;
use reqwest::{Client, Method, StatusCode, Url, multipart};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sha2::{Digest, Sha256};
use thiserror::Error;
use uuid::Uuid;

pub const DEFAULT_HINDSIGHT_API_URL: &str = "http://127.0.0.1:8888";
const DEFAULT_HINDSIGHT_VERSION: &str = "1.3.3";
const HINDSIGHT_LLM_PROVIDER: &str = "openai";
const HINDSIGHT_EMBEDDINGS_PROVIDER: &str = "openai";
const HINDSIGHT_RERANKER_PROVIDER: &str = "cohere";
const HINDSIGHT_CONNECT_TIMEOUT: Duration = Duration::from_secs(10);
const HINDSIGHT_REQUEST_TIMEOUT: Duration = Duration::from_secs(60);
const MAX_OPERATION_WAIT: Duration = Duration::from_secs(120);
const OPERATION_POLL_INTERVAL: Duration = Duration::from_millis(500);

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum HindsightCredentialStatus {
    Configured,
    Missing,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct HindsightModelDisplayConfig {
    pub enabled: bool,
    pub provider: String,
    pub model: Option<String>,
    pub base_url: Option<String>,
    pub credential_status: HindsightCredentialStatus,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct HindsightDeploymentConfig {
    pub version: String,
    pub configuration_source: &'static str,
    pub changes_require_restart: bool,
    pub fail_on_extraction_errors: bool,
    pub llm: HindsightModelDisplayConfig,
    pub embeddings: HindsightModelDisplayConfig,
    pub reranker: HindsightModelDisplayConfig,
}

impl Default for HindsightDeploymentConfig {
    fn default() -> Self {
        Self::from_lookup(|_| None).expect("default Hindsight deployment config must be valid")
    }
}

impl HindsightDeploymentConfig {
    pub fn from_env() -> Result<Self, HindsightError> {
        Self::from_lookup(|key| std::env::var(key).ok())
    }

    fn from_lookup<F>(lookup: F) -> Result<Self, HindsightError>
    where
        F: Fn(&str) -> Option<String>,
    {
        Ok(Self {
            version: DEFAULT_HINDSIGHT_VERSION.to_string(),
            configuration_source: "environment",
            changes_require_restart: true,
            fail_on_extraction_errors: true,
            llm: HindsightModelDisplayConfig {
                enabled: true,
                provider: HINDSIGHT_LLM_PROVIDER.to_string(),
                model: env_value(&lookup, "HINDSIGHT_API_LLM_MODEL")
                    .or_else(|| Some("gpt-4o-mini".to_string())),
                base_url: safe_display_url(env_value(&lookup, "HINDSIGHT_API_LLM_BASE_URL"))?,
                credential_status: credential_status(env_value(
                    &lookup,
                    "HINDSIGHT_API_LLM_API_KEY",
                )),
            },
            embeddings: provider_model_config(
                &lookup,
                "HINDSIGHT_API_EMBEDDINGS",
                HINDSIGHT_EMBEDDINGS_PROVIDER,
                true,
                Some("text-embedding-3-small"),
            )?,
            reranker: provider_model_config(
                &lookup,
                "HINDSIGHT_API_RERANKER",
                HINDSIGHT_RERANKER_PROVIDER,
                true,
                Some("rerank-multilingual-v3.0"),
            )?,
        })
    }
}

fn env_value<F>(lookup: &F, key: &str) -> Option<String>
where
    F: Fn(&str) -> Option<String>,
{
    lookup(key).and_then(|value| {
        let trimmed = value.trim();
        (!trimmed.is_empty()).then(|| trimmed.to_string())
    })
}

fn provider_env_segment(provider: &str) -> String {
    provider
        .chars()
        .map(|character| {
            if character.is_ascii_alphanumeric() {
                character.to_ascii_uppercase()
            } else {
                '_'
            }
        })
        .collect()
}

fn provider_model_config<F>(
    lookup: &F,
    prefix: &str,
    provider: &str,
    enabled: bool,
    default_model: Option<&str>,
) -> Result<HindsightModelDisplayConfig, HindsightError>
where
    F: Fn(&str) -> Option<String>,
{
    let segment = provider_env_segment(provider);
    let model = env_value(lookup, &format!("{prefix}_{segment}_MODEL"))
        .or_else(|| default_model.map(ToOwned::to_owned));
    let base_url = env_value(lookup, &format!("{prefix}_{segment}_BASE_URL"))
        .or_else(|| env_value(lookup, &format!("{prefix}_{segment}_URL")));
    let api_key = env_value(lookup, &format!("{prefix}_{segment}_API_KEY"));
    Ok(HindsightModelDisplayConfig {
        enabled,
        provider: provider.to_string(),
        model,
        base_url: safe_display_url(base_url)?,
        credential_status: credential_status(api_key),
    })
}

fn credential_status(api_key: Option<String>) -> HindsightCredentialStatus {
    if api_key.is_some() {
        HindsightCredentialStatus::Configured
    } else {
        HindsightCredentialStatus::Missing
    }
}

fn safe_display_url(raw: Option<String>) -> Result<Option<String>, HindsightError> {
    let Some(raw) = raw else {
        return Ok(None);
    };
    let mut url = Url::parse(&raw).map_err(|error| {
        HindsightError::InvalidConfig(format!("invalid model base URL: {error}"))
    })?;
    url.set_username("").map_err(|_| {
        HindsightError::InvalidConfig("model base URL cannot be safely displayed".to_string())
    })?;
    url.set_password(None).map_err(|_| {
        HindsightError::InvalidConfig("model base URL cannot be safely displayed".to_string())
    })?;
    Ok(Some(url.to_string().trim_end_matches('/').to_string()))
}

#[derive(Debug, Error)]
pub enum HindsightError {
    #[error("invalid Hindsight configuration: {0}")]
    InvalidConfig(String),
    #[error("invalid Hindsight API URL: {0}")]
    InvalidUrl(String),
    #[error("Hindsight request failed: {0}")]
    Transport(#[from] reqwest::Error),
    #[error("Hindsight returned HTTP {status}: {detail}")]
    Http { status: StatusCode, detail: String },
    #[error("Hindsight returned an invalid response: {0}")]
    InvalidResponse(String),
    #[error("Hindsight operation timed out: {0}")]
    Timeout(String),
}

#[derive(Deserialize)]
struct RecallContextResponse {
    results: Vec<RecallContextItem>,
}

#[derive(Deserialize)]
struct RecallContextItem {
    text: String,
}

/// A malformed item invalidates the response; only an empty results array means no memories.
pub(crate) fn recall_context_text(response: Value) -> Result<String, HindsightError> {
    let response: RecallContextResponse = serde_json::from_value(response).map_err(|_| {
        HindsightError::InvalidResponse("Recall requires a results array of text items".into())
    })?;
    Ok(response
        .results
        .into_iter()
        .map(|item| format!("- {}", item.text.trim()))
        .collect::<Vec<_>>()
        .join("\n"))
}

impl HindsightError {
    pub fn status(&self) -> StatusCode {
        match self {
            Self::Http { status, .. } => *status,
            Self::InvalidConfig(_) | Self::InvalidUrl(_) | Self::InvalidResponse(_) => {
                StatusCode::INTERNAL_SERVER_ERROR
            }
            Self::Transport(_) => StatusCode::BAD_GATEWAY,
            Self::Timeout(_) => StatusCode::GATEWAY_TIMEOUT,
        }
    }

    pub fn public_detail(&self) -> String {
        match self {
            Self::InvalidConfig(_) => "Hindsight configuration is invalid".to_string(),
            Self::InvalidUrl(_) => "Hindsight API URL is invalid".to_string(),
            Self::Transport(_) => "Hindsight service is unavailable".to_string(),
            Self::Http { status, .. } => format!("Hindsight returned HTTP {status}"),
            Self::InvalidResponse(_) => "Hindsight returned an invalid response".to_string(),
            Self::Timeout(_) => "Hindsight operation timed out".to_string(),
        }
    }
}

#[async_trait]
pub trait HindsightPort: Send + Sync {
    async fn health_ready(&self) -> Result<Value, HindsightError>;

    async fn bank_request(
        &self,
        method: Method,
        bank_id: &str,
        path: &[&str],
        query: &[(String, String)],
        body: Option<Value>,
    ) -> Result<Value, HindsightError>;

    async fn export_bank_archive(&self, _bank_id: &str) -> Result<Option<Vec<u8>>, HindsightError> {
        Err(HindsightError::InvalidResponse(
            "Hindsight bank export is not implemented by this adapter".to_string(),
        ))
    }

    async fn import_bank_archive(
        &self,
        _bank_id: &str,
        _archive: Vec<u8>,
    ) -> Result<Value, HindsightError> {
        Err(HindsightError::InvalidResponse(
            "Hindsight bank import is not implemented by this adapter".to_string(),
        ))
    }
}

fn is_loopback_url(url: &Url) -> bool {
    match url.host() {
        Some(url::Host::Ipv4(ip)) => ip.is_loopback(),
        Some(url::Host::Ipv6(ip)) => {
            ip.is_loopback() || ip.to_ipv4_mapped().is_some_and(|v4| v4.is_loopback())
        }
        Some(url::Host::Domain(domain)) => {
            let normalized = domain.trim_end_matches('.').to_ascii_lowercase();
            normalized == "localhost" || normalized.ends_with(".localhost")
        }
        None => false,
    }
}

#[derive(Clone)]
pub struct HttpHindsightClient {
    client: Client,
    base_url: Url,
    max_operation_wait: Duration,
    operation_poll_interval: Duration,
}

impl HttpHindsightClient {
    pub fn new(base_url: &str) -> Result<Self, HindsightError> {
        let normalized = format!("{}/", base_url.trim().trim_end_matches('/'));
        let base_url = Url::parse(&normalized)
            .map_err(|error| HindsightError::InvalidUrl(error.to_string()))?;
        let mut builder = Client::builder()
            .connect_timeout(HINDSIGHT_CONNECT_TIMEOUT)
            .timeout(HINDSIGHT_REQUEST_TIMEOUT);
        if is_loopback_url(&base_url) {
            builder = builder.no_proxy();
        }
        let client = builder.build().map_err(|error| {
            HindsightError::InvalidConfig(format!("failed to build HTTP client: {error}"))
        })?;
        Ok(Self {
            client,
            base_url,
            max_operation_wait: MAX_OPERATION_WAIT,
            operation_poll_interval: OPERATION_POLL_INTERVAL,
        })
    }

    fn url(&self, segments: &[&str]) -> Result<Url, HindsightError> {
        let mut url = self.base_url.clone();
        {
            let mut path = url.path_segments_mut().map_err(|_| {
                HindsightError::InvalidUrl("base URL cannot accept path segments".to_string())
            })?;
            path.pop_if_empty();
            path.extend(segments.iter().copied());
        }
        Ok(url)
    }

    async fn execute_json(
        &self,
        method: Method,
        mut url: Url,
        query: &[(String, String)],
        body: Option<Value>,
    ) -> Result<Value, HindsightError> {
        if !query.is_empty() {
            url.query_pairs_mut().extend_pairs(query.iter());
        }
        let mut request = self.client.request(method, url);
        if let Some(body) = body {
            request = request.json(&body);
        }
        let response = request.send().await?;
        let status = response.status();
        let bytes = response.bytes().await?;
        if !status.is_success() {
            let detail = serde_json::from_slice::<Value>(&bytes)
                .ok()
                .and_then(|payload| {
                    payload
                        .get("detail")
                        .or_else(|| payload.get("message"))
                        .or_else(|| payload.get("error"))
                        .and_then(Value::as_str)
                        .map(ToOwned::to_owned)
                })
                .unwrap_or_else(|| String::from_utf8_lossy(&bytes).into_owned());
            return Err(HindsightError::Http { status, detail });
        }
        if bytes.is_empty() {
            return Ok(Value::Null);
        }
        serde_json::from_slice(&bytes)
            .map_err(|error| HindsightError::InvalidResponse(error.to_string()))
    }

    async fn wait_for_operation(
        &self,
        bank_id: &str,
        operation_id: &str,
    ) -> Result<Value, HindsightError> {
        self.wait_for_operation_with_bounds(
            bank_id,
            operation_id,
            self.max_operation_wait,
            self.operation_poll_interval,
        )
        .await
    }

    async fn wait_for_operation_with_bounds(
        &self,
        bank_id: &str,
        operation_id: &str,
        max_wait: Duration,
        poll_interval: Duration,
    ) -> Result<Value, HindsightError> {
        let deadline = tokio::time::Instant::now() + max_wait;
        loop {
            let remaining = deadline.saturating_duration_since(tokio::time::Instant::now());
            if remaining.is_zero() {
                return Err(HindsightError::Timeout(format!(
                    "operation {operation_id} did not complete within {}ms",
                    max_wait.as_millis()
                )));
            }
            let operation = tokio::time::timeout(
                remaining,
                self.bank_request(
                    Method::GET,
                    bank_id,
                    &["operations", operation_id],
                    &[],
                    None,
                ),
            )
            .await
            .map_err(|_| {
                HindsightError::Timeout(format!(
                    "operation {operation_id} did not complete within {}ms",
                    max_wait.as_millis()
                ))
            })??;
            match operation.get("status").and_then(Value::as_str) {
                Some("completed") => return Ok(operation),
                Some("pending" | "processing" | "running") => {
                    let sleep_for = deadline
                        .saturating_duration_since(tokio::time::Instant::now())
                        .min(poll_interval);
                    if sleep_for.is_zero() {
                        return Err(HindsightError::Timeout(format!(
                            "operation {operation_id} did not complete within {}ms",
                            max_wait.as_millis()
                        )));
                    }
                    tokio::time::sleep(sleep_for).await;
                }
                Some("failed" | "cancelled") => {
                    let detail = operation
                        .get("error")
                        .or_else(|| operation.get("error_message"))
                        .and_then(Value::as_str)
                        .unwrap_or("operation did not complete");
                    return Err(HindsightError::InvalidResponse(format!(
                        "operation {operation_id} failed: {detail}"
                    )));
                }
                Some(status) => {
                    return Err(HindsightError::InvalidResponse(format!(
                        "operation {operation_id} returned unknown status {status}"
                    )));
                }
                None => {
                    return Err(HindsightError::InvalidResponse(format!(
                        "operation {operation_id} response is missing status"
                    )));
                }
            }
        }
    }

    async fn response_json(response: reqwest::Response) -> Result<Value, HindsightError> {
        let status = response.status();
        let bytes = response.bytes().await?;
        if !status.is_success() {
            let detail = serde_json::from_slice::<Value>(&bytes)
                .ok()
                .and_then(|payload| {
                    payload
                        .get("detail")
                        .or_else(|| payload.get("message"))
                        .or_else(|| payload.get("error"))
                        .and_then(Value::as_str)
                        .map(ToOwned::to_owned)
                })
                .unwrap_or_else(|| String::from_utf8_lossy(&bytes).into_owned());
            return Err(HindsightError::Http { status, detail });
        }
        serde_json::from_slice(&bytes)
            .map_err(|error| HindsightError::InvalidResponse(error.to_string()))
    }
}

#[async_trait]
impl HindsightPort for HttpHindsightClient {
    async fn health_ready(&self) -> Result<Value, HindsightError> {
        let url = self.url(&["health", "ready"])?;
        self.execute_json(Method::GET, url, &[], None).await
    }

    async fn bank_request(
        &self,
        method: Method,
        bank_id: &str,
        path: &[&str],
        query: &[(String, String)],
        body: Option<Value>,
    ) -> Result<Value, HindsightError> {
        let mut segments = vec!["v1", "default", "banks", bank_id];
        segments.extend_from_slice(path);
        let url = self.url(&segments)?;
        self.execute_json(method, url, query, body).await
    }

    async fn export_bank_archive(&self, bank_id: &str) -> Result<Option<Vec<u8>>, HindsightError> {
        let submitted = match self
            .bank_request(
                Method::POST,
                bank_id,
                &["document-transfer", "export"],
                &[("include_observations".to_string(), "true".to_string())],
                None,
            )
            .await
        {
            Ok(value) => value,
            Err(HindsightError::Http {
                status: StatusCode::NOT_FOUND,
                ..
            }) => return Ok(None),
            Err(error) => return Err(error),
        };
        let operation_id = submitted
            .get("operation_id")
            .and_then(Value::as_str)
            .ok_or_else(|| {
                HindsightError::InvalidResponse(
                    "bank export response is missing operation_id".to_string(),
                )
            })?;
        let operation = self.wait_for_operation(bank_id, operation_id).await?;
        let download_url = operation
            .get("result_metadata")
            .and_then(Value::as_object)
            .and_then(|metadata| metadata.get("download_url"))
            .and_then(Value::as_str)
            .filter(|url| url.starts_with("/v1/default/files/download/"))
            .ok_or_else(|| {
                HindsightError::InvalidResponse(
                    "completed bank export is missing a valid download_url".to_string(),
                )
            })?;
        let url = self
            .base_url
            .join(download_url)
            .map_err(|error| HindsightError::InvalidUrl(error.to_string()))?;
        let response = self.client.get(url).send().await?;
        let status = response.status();
        let bytes = response.bytes().await?;
        if !status.is_success() {
            return Err(HindsightError::Http {
                status,
                detail: String::from_utf8_lossy(&bytes).into_owned(),
            });
        }
        if bytes.is_empty() {
            return Err(HindsightError::InvalidResponse(
                "bank export download returned an empty archive".to_string(),
            ));
        }
        Ok(Some(bytes.to_vec()))
    }

    async fn import_bank_archive(
        &self,
        bank_id: &str,
        archive: Vec<u8>,
    ) -> Result<Value, HindsightError> {
        if archive.is_empty() {
            return Err(HindsightError::InvalidResponse(
                "bank import archive is empty".to_string(),
            ));
        }
        let mut url = self.url(&["v1", "default", "banks", bank_id, "document-transfer"])?;
        url.query_pairs_mut().append_pair("on_conflict", "replace");
        let part = multipart::Part::bytes(archive)
            .file_name("bank.zip")
            .mime_str("application/zip")?;
        let response = self
            .client
            .post(url)
            .multipart(multipart::Form::new().part("file", part))
            .send()
            .await?;
        let submitted = Self::response_json(response).await?;
        let operation_id = submitted
            .get("operation_id")
            .and_then(Value::as_str)
            .ok_or_else(|| {
                HindsightError::InvalidResponse(
                    "bank import response is missing operation_id".to_string(),
                )
            })?;
        self.wait_for_operation(bank_id, operation_id).await
    }
}

pub fn build_hindsight_client_from_env() -> Result<Arc<dyn HindsightPort>, HindsightError> {
    let base_url = std::env::var("HINDSIGHT_API_URL")
        .unwrap_or_else(|_| DEFAULT_HINDSIGHT_API_URL.to_string());
    Ok(Arc::new(HttpHindsightClient::new(&base_url)?))
}

pub fn memory_bank_id(user_id: Uuid, character_id: Uuid) -> String {
    let mut hasher = Sha256::new();
    hasher.update(b"blackbox-memory-bank-v1\0");
    hasher.update(user_id.as_bytes());
    hasher.update(character_id.as_bytes());
    let digest = hasher.finalize();
    let suffix = digest[..16]
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    format!("bb-{suffix}")
}

#[cfg(test)]
mod tests {
    use std::{
        collections::HashMap,
        sync::{Arc, Mutex},
    };

    use axum::{
        Json, Router,
        body::{Body, to_bytes},
        extract::{Request, State},
        http::StatusCode,
    };
    use serde_json::{Value, json};
    use tokio::net::TcpListener;

    use super::{
        HindsightCredentialStatus, HindsightDeploymentConfig, HindsightError, HindsightPort,
        HttpHindsightClient, memory_bank_id,
    };
    use uuid::Uuid;

    #[test]
    fn recall_context_rejects_malformed_items_without_discarding_them() {
        for response in [
            json!({}),
            json!({"results":null}),
            json!({"results":[{}]}),
            json!({"results":[{"text":"valid"},{"text":42}]}),
        ] {
            assert!(super::recall_context_text(response).is_err());
        }
        assert_eq!(
            super::recall_context_text(json!({"results":[]})).unwrap(),
            ""
        );
        assert_eq!(super::recall_context_text(json!({"results":[{"text":"  一起散步  ","id":"memory-1"},{"text":"Second memory"}]})).unwrap(),"- 一起散步\n- Second memory");
    }

    #[derive(Debug, Clone, PartialEq)]
    struct CapturedRequest {
        method: String,
        path: String,
        query: Option<String>,
        body: Value,
    }

    #[derive(Clone, Default)]
    struct CaptureState {
        requests: Arc<Mutex<Vec<CapturedRequest>>>,
    }

    async fn capture_request(
        State(state): State<CaptureState>,
        request: Request,
    ) -> (StatusCode, Json<Value>) {
        let method = request.method().to_string();
        let path = request.uri().path().to_string();
        let query = request.uri().query().map(ToOwned::to_owned);
        let bytes = to_bytes(request.into_body(), usize::MAX)
            .await
            .expect("request body");
        let body = if bytes.is_empty() {
            Value::Null
        } else {
            serde_json::from_slice(&bytes).expect("json request body")
        };
        state
            .requests
            .lock()
            .expect("capture lock")
            .push(CapturedRequest {
                method,
                path,
                query,
                body,
            });
        (StatusCode::OK, Json(json!({"items": [], "total": 0})))
    }

    async fn upstream_failure(_request: Request<Body>) -> (StatusCode, Json<Value>) {
        (
            StatusCode::BAD_GATEWAY,
            Json(json!({"detail": "extraction failed"})),
        )
    }

    async fn spawn_server(router: Router) -> String {
        let listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind test server");
        let address = listener.local_addr().expect("test server address");
        tokio::spawn(async move {
            axum::serve(listener, router)
                .await
                .expect("serve test server");
        });
        format!("http://{address}")
    }

    #[test]
    fn deployment_config_defaults_match_compose_defaults() {
        let config = HindsightDeploymentConfig::default();

        assert_eq!(config.version, "1.3.3");
        assert_eq!(config.configuration_source, "environment");
        assert!(config.changes_require_restart);
        assert!(config.fail_on_extraction_errors);
        assert_eq!(config.llm.provider, "openai");
        assert_eq!(config.llm.model.as_deref(), Some("gpt-4o-mini"));
        assert_eq!(
            config.llm.credential_status,
            HindsightCredentialStatus::Missing
        );
        assert_eq!(config.embeddings.provider, "openai");
        assert_eq!(
            config.embeddings.model.as_deref(),
            Some("text-embedding-3-small")
        );
        assert_eq!(
            config.embeddings.credential_status,
            HindsightCredentialStatus::Missing
        );
        assert_eq!(config.reranker.provider, "cohere");
        assert_eq!(
            config.reranker.model.as_deref(),
            Some("rerank-multilingual-v3.0")
        );
        assert_eq!(
            config.reranker.credential_status,
            HindsightCredentialStatus::Missing
        );
        assert!(config.reranker.enabled);
    }

    #[test]
    fn deployment_config_reads_provider_specific_values_without_exposing_secrets() {
        let values = HashMap::from([
            ("HINDSIGHT_API_LLM_API_KEY", "llm-secret"),
            ("HINDSIGHT_API_LLM_MODEL", "gpt-5.6-terra"),
            (
                "HINDSIGHT_API_LLM_BASE_URL",
                "https://user:password@example.com/v1/",
            ),
            (
                "HINDSIGHT_API_EMBEDDINGS_OPENAI_API_KEY",
                "embedding-secret",
            ),
            (
                "HINDSIGHT_API_EMBEDDINGS_OPENAI_MODEL",
                "text-embedding-3-small",
            ),
            (
                "HINDSIGHT_API_EMBEDDINGS_OPENAI_BASE_URL",
                "https://embeddings.example.com/v1",
            ),
            ("HINDSIGHT_API_RERANKER_COHERE_API_KEY", "reranker-secret"),
            ("HINDSIGHT_API_RERANKER_COHERE_MODEL", "custom-reranker"),
            (
                "HINDSIGHT_API_RERANKER_COHERE_BASE_URL",
                "https://reranker.example.com/v1/rerank",
            ),
        ]);
        let config = HindsightDeploymentConfig::from_lookup(|key| {
            values.get(key).map(|value| (*value).to_string())
        })
        .expect("config should parse");

        assert_eq!(config.llm.model.as_deref(), Some("gpt-5.6-terra"));
        assert_eq!(
            config.llm.base_url.as_deref(),
            Some("https://example.com/v1")
        );
        assert_eq!(
            config.llm.credential_status,
            HindsightCredentialStatus::Configured
        );
        assert_eq!(
            config.embeddings.model.as_deref(),
            Some("text-embedding-3-small")
        );
        assert_eq!(
            config.embeddings.credential_status,
            HindsightCredentialStatus::Configured
        );
        assert!(config.reranker.enabled);
        assert_eq!(config.reranker.provider, "cohere");
        assert_eq!(config.reranker.model.as_deref(), Some("custom-reranker"));
        assert_eq!(
            config.reranker.base_url.as_deref(),
            Some("https://reranker.example.com/v1/rerank")
        );
        assert_eq!(
            config.reranker.credential_status,
            HindsightCredentialStatus::Configured
        );

        let serialized = serde_json::to_string(&config).expect("serialize config");
        assert!(!serialized.contains("llm-secret"));
        assert!(!serialized.contains("embedding-secret"));
        assert!(!serialized.contains("reranker-secret"));
        assert!(!serialized.contains("password"));
    }

    #[test]
    fn deployment_config_does_not_allow_env_to_override_fixed_runtime_choices() {
        let values = HashMap::from([
            ("HINDSIGHT_VERSION", "latest"),
            ("HINDSIGHT_API_LLM_PROVIDER", "local"),
            ("HINDSIGHT_API_EMBEDDINGS_PROVIDER", "local"),
            ("HINDSIGHT_API_ENABLE_RERANKING", "false"),
            ("HINDSIGHT_API_RERANKER_PROVIDER", "local"),
            ("HINDSIGHT_API_FAIL_ON_EXTRACTION_ERRORS", "false"),
        ]);
        let config = HindsightDeploymentConfig::from_lookup(|key| {
            values.get(key).map(|value| (*value).to_string())
        })
        .expect("fixed config should parse");

        assert_eq!(config.version, "1.3.3");
        assert_eq!(config.llm.provider, "openai");
        assert_eq!(config.embeddings.provider, "openai");
        assert_eq!(config.reranker.provider, "cohere");
        assert!(config.reranker.enabled);
        assert!(config.fail_on_extraction_errors);
    }

    #[test]
    fn bank_ids_are_stable_and_scoped_to_user_and_character() {
        let user = Uuid::parse_str("00000000-0000-0000-0000-000000000001").unwrap();
        let character = Uuid::parse_str("00000000-0000-0000-0000-000000000002").unwrap();
        let other_character = Uuid::parse_str("00000000-0000-0000-0000-000000000003").unwrap();

        assert_eq!(
            memory_bank_id(user, character),
            memory_bank_id(user, character)
        );
        assert_ne!(
            memory_bank_id(user, character),
            memory_bank_id(user, other_character)
        );
        assert!(memory_bank_id(user, character).starts_with("bb-"));
    }

    #[tokio::test]
    async fn bank_request_maps_method_path_query_and_json_body() {
        let state = CaptureState::default();
        let base_url = spawn_server(
            Router::new()
                .fallback(capture_request)
                .with_state(state.clone()),
        )
        .await;
        let client = HttpHindsightClient::new(&base_url).expect("client");

        let response = client
            .bank_request(
                reqwest::Method::PATCH,
                "bank-one",
                &["documents", "conversation:abc/def"],
                &[("tags".to_string(), "profile:123".to_string())],
                Some(json!({"tags": ["profile:123"]})),
            )
            .await
            .expect("request succeeds");

        assert_eq!(response, json!({"items": [], "total": 0}));
        assert_eq!(
            state.requests.lock().expect("capture lock").as_slice(),
            &[CapturedRequest {
                method: "PATCH".to_string(),
                path: "/v1/default/banks/bank-one/documents/conversation:abc%2Fdef".to_string(),
                query: Some("tags=profile%3A123".to_string()),
                body: json!({"tags": ["profile:123"]}),
            }]
        );
    }

    #[tokio::test]
    async fn bank_request_exposes_upstream_http_failure() {
        let base_url = spawn_server(Router::new().fallback(upstream_failure)).await;
        let client = HttpHindsightClient::new(&base_url).expect("client");

        let error = client
            .bank_request(
                reqwest::Method::POST,
                "bank-one",
                &["memories", "recall"],
                &[],
                Some(json!({"query": "hello"})),
            )
            .await
            .expect_err("upstream failure must surface");

        match error {
            HindsightError::Http { status, detail } => {
                assert_eq!(status, reqwest::StatusCode::BAD_GATEWAY);
                assert_eq!(detail, "extraction failed");
            }
            other => panic!("unexpected error: {other}"),
        }
    }

    #[test]
    fn public_errors_do_not_expose_infrastructure_identifiers() {
        let url_error = HindsightError::InvalidUrl(
            "http://127.0.0.1:8888/v1/default/banks/bb-secret".to_string(),
        );
        assert_eq!(url_error.public_detail(), "Hindsight API URL is invalid");

        let http_error = HindsightError::Http {
            status: reqwest::StatusCode::BAD_GATEWAY,
            detail: "bank bb-secret failed at http://hindsight:8888".to_string(),
        };
        assert_eq!(
            http_error.public_detail(),
            "Hindsight returned HTTP 502 Bad Gateway"
        );

        let timeout_error = HindsightError::Timeout(
            "operation op-secret did not complete within 120000ms".to_string(),
        );
        assert_eq!(timeout_error.status(), reqwest::StatusCode::GATEWAY_TIMEOUT);
        assert_eq!(
            timeout_error.public_detail(),
            "Hindsight operation timed out"
        );
    }

    #[test]
    fn loopback_url_detection_covers_ipv4_ipv6_and_localhost_variants() {
        for loopback in [
            "http://localhost:8888",
            "http://LOCALHOST.:8888",
            "http://hindsight.localhost:8888",
            "http://127.0.0.1:8888",
            "http://[::1]:8888",
            "http://[::ffff:127.0.0.1]:8888",
        ] {
            let parsed = reqwest::Url::parse(loopback).expect("url should parse");
            assert!(
                super::is_loopback_url(&parsed),
                "expected loopback for {loopback}"
            );
        }
        for remote in [
            "https://hindsight.example.com",
            "http://10.0.0.5:8888",
            "https://notlocalhost.example.com",
        ] {
            let parsed = reqwest::Url::parse(remote).expect("url should parse");
            assert!(
                !super::is_loopback_url(&parsed),
                "expected non-loopback for {remote}"
            );
        }
    }

    #[tokio::test]
    async fn wait_for_operation_times_out_when_deadline_is_exceeded() {
        let base_url = spawn_server(Router::new().fallback(|_request: Request<Body>| async {
            (StatusCode::OK, Json(json!({"status": "pending"})))
        }))
        .await;
        let client = HttpHindsightClient::new(&base_url).expect("client");

        let error = client
            .wait_for_operation_with_bounds(
                "bank-one",
                "op-stuck",
                std::time::Duration::from_millis(60),
                std::time::Duration::from_millis(15),
            )
            .await
            .expect_err("stuck pending operation must time out");

        assert!(matches!(error, HindsightError::Timeout(_)));
        assert_eq!(error.status(), reqwest::StatusCode::GATEWAY_TIMEOUT);
        assert_eq!(error.public_detail(), "Hindsight operation timed out");
    }
}
