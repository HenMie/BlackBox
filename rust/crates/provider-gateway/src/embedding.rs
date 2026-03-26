use reqwest::Client;
use serde::{Deserialize, Serialize};
use thiserror::Error;

use crate::model_policy::AdapterKind;

const DEFAULT_OPENAI_BASE_URL: &str = "https://api.openai.com/v1";
const DEFAULT_GEMINI_BASE_URL: &str = "https://generativelanguage.googleapis.com/v1beta/models";

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct EmbeddingRuntimeResponse {
    pub provider: &'static str,
    pub model: String,
    pub vector: Vec<f32>,
    pub prompt_tokens: u32,
    pub total_tokens: u32,
    pub cache_read_prompt_tokens: u32,
}

#[derive(Debug, Error)]
pub enum EmbeddingRuntimeError {
    #[error("adapter {0} does not support embedding")]
    UnsupportedAdapter(&'static str),
    #[error("http request failed: {0}")]
    Http(#[from] reqwest::Error),
    #[error("embedding request failed with HTTP {status}: {body}")]
    HttpStatus { status: u16, body: String },
    #[error("embedding response is missing vector data")]
    MissingVector,
}

#[derive(Debug, Deserialize)]
struct OpenAiEmbeddingItem {
    embedding: Vec<f32>,
}

#[derive(Debug, Default, Deserialize)]
struct OpenAiPromptTokenDetails {
    #[serde(default)]
    cached_tokens: u32,
}

#[derive(Debug, Default, Deserialize)]
struct OpenAiUsage {
    #[serde(default)]
    prompt_tokens: u32,
    #[serde(default)]
    total_tokens: u32,
    #[serde(default)]
    prompt_tokens_details: OpenAiPromptTokenDetails,
}

#[derive(Debug, Deserialize)]
struct OpenAiEmbeddingResponse {
    data: Vec<OpenAiEmbeddingItem>,
    #[serde(default)]
    usage: OpenAiUsage,
}

#[derive(Debug, Deserialize)]
struct GeminiEmbeddingValues {
    values: Vec<f32>,
}

#[derive(Debug, Default, Deserialize)]
struct GeminiUsageMetadata {
    #[serde(default, rename = "promptTokenCount", alias = "prompt_token_count")]
    prompt_token_count: u32,
    #[serde(default, rename = "totalTokenCount", alias = "total_token_count")]
    total_token_count: u32,
    #[serde(
        default,
        rename = "cachedContentTokenCount",
        alias = "cached_content_token_count"
    )]
    cached_content_token_count: u32,
}

#[derive(Debug, Deserialize)]
struct GeminiEmbeddingResponse {
    embedding: GeminiEmbeddingValues,
    #[serde(default, rename = "usageMetadata")]
    usage_metadata: GeminiUsageMetadata,
}

fn openai_embedding_url(base_url: Option<&str>) -> String {
    format!(
        "{}/embeddings",
        base_url
            .unwrap_or(DEFAULT_OPENAI_BASE_URL)
            .trim_end_matches('/')
    )
}

fn gemini_embedding_url(base_url: Option<&str>, model: &str) -> String {
    let normalized_model = model.trim().trim_start_matches("models/");
    format!(
        "{}/{}:embedContent",
        base_url
            .unwrap_or(DEFAULT_GEMINI_BASE_URL)
            .trim_end_matches('/'),
        normalized_model
    )
}

async fn parse_http_error(response: reqwest::Response) -> EmbeddingRuntimeError {
    let status = response.status().as_u16();
    let body = response
        .text()
        .await
        .unwrap_or_else(|_| "<unreadable-body>".to_string());
    EmbeddingRuntimeError::HttpStatus { status, body }
}

pub async fn embed_text_with_reqwest(
    client: &Client,
    adapter_kind: AdapterKind,
    api_key: &str,
    model: &str,
    base_url: Option<&str>,
    text: &str,
) -> Result<EmbeddingRuntimeResponse, EmbeddingRuntimeError> {
    match adapter_kind {
        AdapterKind::OfficialOpenAi | AdapterKind::OpenAiCompat => {
            let response = client
                .post(openai_embedding_url(base_url))
                .bearer_auth(api_key)
                .json(&serde_json::json!({
                    "model": model,
                    "input": text,
                }))
                .send()
                .await?;
            if !response.status().is_success() {
                return Err(parse_http_error(response).await);
            }
            let payload: OpenAiEmbeddingResponse = response.json().await?;
            let item = payload
                .data
                .into_iter()
                .next()
                .ok_or(EmbeddingRuntimeError::MissingVector)?;
            Ok(EmbeddingRuntimeResponse {
                provider: "openai",
                model: model.to_string(),
                vector: item.embedding,
                prompt_tokens: payload.usage.prompt_tokens,
                total_tokens: payload.usage.total_tokens,
                cache_read_prompt_tokens: payload.usage.prompt_tokens_details.cached_tokens,
            })
        }
        AdapterKind::OpenAiCompatLiteLlm => Err(EmbeddingRuntimeError::UnsupportedAdapter(
            adapter_kind.as_str(),
        )),
        AdapterKind::Gemini => {
            let response = client
                .post(gemini_embedding_url(base_url, model))
                .header("x-goog-api-key", api_key)
                .json(&serde_json::json!({
                    "content": {
                        "parts": [
                            { "text": text }
                        ]
                    }
                }))
                .send()
                .await?;
            if !response.status().is_success() {
                return Err(parse_http_error(response).await);
            }
            let payload: GeminiEmbeddingResponse = response.json().await?;
            if payload.embedding.values.is_empty() {
                return Err(EmbeddingRuntimeError::MissingVector);
            }
            Ok(EmbeddingRuntimeResponse {
                provider: "gemini",
                model: model.to_string(),
                vector: payload.embedding.values,
                prompt_tokens: payload.usage_metadata.prompt_token_count,
                total_tokens: payload.usage_metadata.total_token_count,
                cache_read_prompt_tokens: payload.usage_metadata.cached_content_token_count,
            })
        }
        AdapterKind::Claude | AdapterKind::NovelAi => Err(
            EmbeddingRuntimeError::UnsupportedAdapter(adapter_kind.as_str()),
        ),
    }
}

#[cfg(test)]
mod tests {
    use super::{
        AdapterKind, EmbeddingRuntimeError, GeminiEmbeddingResponse, OpenAiEmbeddingResponse,
        gemini_embedding_url, openai_embedding_url,
    };

    #[test]
    fn openai_embedding_endpoint_uses_v1_embeddings_path() {
        assert_eq!(
            openai_embedding_url(Some("https://api.deepseek.com/v1")),
            "https://api.deepseek.com/v1/embeddings"
        );
        assert_eq!(
            openai_embedding_url(None),
            "https://api.openai.com/v1/embeddings"
        );
    }

    #[test]
    fn gemini_embedding_endpoint_appends_model_once() {
        assert_eq!(
            gemini_embedding_url(
                Some("https://generativelanguage.googleapis.com/v1beta/models"),
                "text-embedding-004",
            ),
            "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent"
        );
        assert_eq!(
            gemini_embedding_url(
                Some("https://generativelanguage.googleapis.com/v1beta/models"),
                "models/text-embedding-004",
            ),
            "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent"
        );
    }

    #[test]
    fn parse_openai_embedding_response_reads_cached_tokens() {
        let payload: OpenAiEmbeddingResponse = serde_json::from_value(serde_json::json!({
            "data": [{"embedding": [0.1, 0.2, 0.3]}],
            "usage": {
                "prompt_tokens": 12,
                "total_tokens": 12,
                "prompt_tokens_details": {
                    "cached_tokens": 7
                }
            }
        }))
        .expect("payload should parse");

        assert_eq!(payload.data[0].embedding, vec![0.1, 0.2, 0.3]);
        assert_eq!(payload.usage.prompt_tokens, 12);
        assert_eq!(payload.usage.total_tokens, 12);
        assert_eq!(payload.usage.prompt_tokens_details.cached_tokens, 7);
    }

    #[test]
    fn parse_gemini_embedding_response_reads_usage_metadata() {
        let payload: GeminiEmbeddingResponse = serde_json::from_value(serde_json::json!({
            "embedding": {
                "values": [0.4, 0.5]
            },
            "usageMetadata": {
                "promptTokenCount": 9,
                "totalTokenCount": 9,
                "cachedContentTokenCount": 2
            }
        }))
        .expect("payload should parse");

        assert_eq!(payload.embedding.values, vec![0.4, 0.5]);
        assert_eq!(payload.usage_metadata.prompt_token_count, 9);
        assert_eq!(payload.usage_metadata.total_token_count, 9);
        assert_eq!(payload.usage_metadata.cached_content_token_count, 2);
    }

    #[tokio::test]
    async fn reject_embedding_for_unsupported_adapter_kinds() {
        let client = reqwest::Client::new();
        let err = super::embed_text_with_reqwest(
            &client,
            AdapterKind::Claude,
            "sk-test",
            "claude-3-7-sonnet",
            None,
            "hello",
        )
        .await
        .expect_err("claude embedding should be rejected");

        assert!(matches!(
            err,
            EmbeddingRuntimeError::UnsupportedAdapter("claude")
        ));

        let litellm_err = super::embed_text_with_reqwest(
            &client,
            AdapterKind::OpenAiCompatLiteLlm,
            "sk-test",
            "text-embedding-3-small",
            Some("https://api.deepseek.com/v1"),
            "hello",
        )
        .await
        .expect_err("litellm compat should stay explicit until real runtime exists");

        assert!(matches!(
            litellm_err,
            EmbeddingRuntimeError::UnsupportedAdapter("openai_compat_litellm")
        ));
    }
}
