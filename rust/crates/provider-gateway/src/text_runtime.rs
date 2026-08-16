use async_trait::async_trait;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use thiserror::Error;
use uuid::Uuid;

use blackbox_auth::{AuthCryptoError, decrypt_api_key};

use crate::model_policy::{
    AdapterKind, ModelPolicyError, Pricing, ensure_task_capability, normalize_base_url,
    resolve_adapter_kind,
};

const PRESET_TYPE_TEXT: &str = "text";
const PRESET_TYPE_EMBEDDING: &str = "embedding";
const PRESET_TYPE_IMAGE_GENERATION: &str = "image_generation";
const PRESET_TYPE_RERANK: &str = "rerank";
const DEFAULT_OPENAI_BASE_URL: &str = "https://api.openai.com/v1";
const DEFAULT_GEMINI_BASE_URL: &str = "https://generativelanguage.googleapis.com/v1beta/models";
const DEFAULT_CLAUDE_BASE_URL: &str = "https://api.anthropic.com";
const CLAUDE_API_VERSION: &str = "2023-06-01";

#[derive(Debug, Clone, PartialEq)]
pub struct TextRuntimePricing {
    pub model_preset_id: Option<Uuid>,
    pub pricing: Pricing,
}

#[derive(Debug, Clone, PartialEq)]
pub struct TextRuntimeRequest {
    pub user_id: Uuid,
    pub task_type: String,
    pub provider: String,
    pub model: String,
    pub base_url: Option<String>,
    pub encrypted_api_key: String,
    pub pricing: TextRuntimePricing,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ResolvedTextRuntime {
    pub adapter_kind: AdapterKind,
    pub provider: String,
    pub model: String,
    pub base_url: Option<String>,
    pub api_key: String,
    pub pricing: TextRuntimePricing,
}

#[derive(Debug, Clone, PartialEq)]
pub struct TextRuntimeResponse {
    pub provider: String,
    pub model: String,
    pub content: String,
    pub prompt_tokens: u32,
    pub cache_write_prompt_tokens: u32,
    pub cache_read_prompt_tokens: u32,
    pub completion_tokens: u32,
    pub total_tokens: u32,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ExecutedTextRuntime {
    pub resolved: ResolvedTextRuntime,
    pub response: TextRuntimeResponse,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct TextRuntimeImage {
    pub media_type: String,
    pub data: String,
}

#[derive(Debug, Error)]
pub enum TextRuntimeError {
    #[error("adapter {0} does not support text generation")]
    UnsupportedAdapter(&'static str),
    #[error("adapter {0} does not support reasoning")]
    UnsupportedReasoningAdapter(&'static str),
    #[error("invalid reasoning_effort '{0}'; expected low, medium, or high")]
    InvalidReasoningEffort(String),
    #[error("http request failed: {0}")]
    Http(#[from] reqwest::Error),
    #[error("text generation request failed with HTTP {status}: {body}")]
    HttpStatus { status: u16, body: String },
    #[error("text generation response is missing content")]
    MissingContent,
}

#[derive(Debug, Error)]
pub enum TextRuntimeServiceError {
    #[error(transparent)]
    Sqlx(#[from] sqlx::Error),
    #[error(transparent)]
    Crypto(#[from] AuthCryptoError),
    #[error(transparent)]
    ModelPolicy(#[from] ModelPolicyError),
    #[error(transparent)]
    Runtime(#[from] TextRuntimeError),
    #[error("no text-capable model profile configured for user {0} task {1}")]
    MissingProfile(Uuid, String),
    #[error("model preset {0} not found or not accessible")]
    MissingPreset(Uuid),
    #[error("no valid provider credential for provider {provider}")]
    MissingCredential { provider: String },
    #[error("task {task_type} requires a text preset, got {actual_type}")]
    InvalidPresetType {
        task_type: String,
        actual_type: String,
    },
}

#[derive(Debug, Clone, PartialEq)]
struct ModelPresetRuntimeRow {
    id: Uuid,
    provider: String,
    base_url: Option<String>,
    encrypted_key: String,
    model_name: String,
    preset_type: String,
    pricing: Pricing,
}

fn parse_model_preset_id(config: Option<&serde_json::Value>) -> Option<Uuid> {
    config
        .and_then(|json| json.get("model_preset_id"))
        .and_then(serde_json::Value::as_str)
        .and_then(|raw| Uuid::parse_str(raw).ok())
}

fn canonicalize_stored_preset_type(raw: &str, provider: &str, model_name: &str) -> &'static str {
    let normalized = raw.trim().to_ascii_lowercase().replace('-', "_");
    match normalized.as_str() {
        PRESET_TYPE_EMBEDDING | "embed" | "embeddings" => PRESET_TYPE_EMBEDDING,
        PRESET_TYPE_IMAGE_GENERATION | "image" | "images" | "img" | "image_gen" | "imagegen" => {
            PRESET_TYPE_IMAGE_GENERATION
        }
        PRESET_TYPE_RERANK | "reranker" | "memory_rerank" => PRESET_TYPE_RERANK,
        PRESET_TYPE_TEXT | "chat" | "llm" | "main_chat" | "table_fill" | "memory_query"
        | "vision" => infer_preset_type_from_provider_model(provider, model_name),
        _ => infer_preset_type_from_provider_model(provider, model_name),
    }
}

fn infer_preset_type_from_provider_model(provider: &str, model_name: &str) -> &'static str {
    let provider_key = provider.trim().to_ascii_lowercase();
    let model_key = model_name.trim().to_ascii_lowercase();
    if provider_key == "novelai" {
        return PRESET_TYPE_IMAGE_GENERATION;
    }
    if model_key.contains("embedding") || model_key.starts_with("text-embedding") {
        return PRESET_TYPE_EMBEDDING;
    }
    if [
        "dall-e",
        "dalle",
        "diffusion",
        "stable-diffusion",
        "sdxl",
        "flux",
    ]
    .iter()
    .any(|hint| model_key.contains(hint))
    {
        return PRESET_TYPE_IMAGE_GENERATION;
    }
    PRESET_TYPE_TEXT
}

fn ensure_text_preset_type(
    task_type: &str,
    preset_type: &str,
    provider: &str,
    model_name: &str,
) -> Result<(), TextRuntimeServiceError> {
    let actual_type = canonicalize_stored_preset_type(preset_type, provider, model_name);
    if actual_type == PRESET_TYPE_TEXT {
        return Ok(());
    }
    Err(TextRuntimeServiceError::InvalidPresetType {
        task_type: task_type.to_string(),
        actual_type: actual_type.to_string(),
    })
}

fn build_request_from_preset(
    user_id: Uuid,
    task_type: &str,
    preset: ModelPresetRuntimeRow,
    include_pricing: bool,
) -> Result<TextRuntimeRequest, TextRuntimeServiceError> {
    ensure_text_preset_type(
        task_type,
        &preset.preset_type,
        &preset.provider,
        &preset.model_name,
    )?;
    Ok(TextRuntimeRequest {
        user_id,
        task_type: task_type.to_string(),
        provider: preset.provider,
        model: preset.model_name,
        base_url: preset.base_url,
        encrypted_api_key: preset.encrypted_key,
        pricing: TextRuntimePricing {
            model_preset_id: include_pricing.then_some(preset.id),
            pricing: if include_pricing {
                preset.pricing
            } else {
                Pricing {
                    input_price_per_million: 0.0,
                    cache_write_input_price_per_million: 0.0,
                    cache_read_input_price_per_million: 0.0,
                    output_price_per_million: 0.0,
                }
            },
        },
    })
}

#[async_trait]
pub trait TextRuntimeResolver: Send + Sync {
    async fn resolve_for_user_task(
        &self,
        user_id: Uuid,
        task_type: &str,
    ) -> Result<TextRuntimeRequest, TextRuntimeServiceError>;
}

pub struct SqlxTextRuntimeResolver {
    pool: PgPool,
}

impl SqlxTextRuntimeResolver {
    pub fn new(pool: PgPool) -> Self {
        Self { pool }
    }

    async fn load_preset_by_id(
        &self,
        user_id: Uuid,
        preset_id: Uuid,
    ) -> Result<ModelPresetRuntimeRow, TextRuntimeServiceError> {
        let row = sqlx::query(
            "SELECT id, provider, base_url, encrypted_key, model_name, preset_type,
                    input_price_per_million, cache_write_input_price_per_million,
                    cache_read_input_price_per_million, output_price_per_million
             FROM model_presets
             WHERE id = $1
               AND (user_id IS NULL OR user_id = $2)
             LIMIT 1",
        )
        .bind(preset_id)
        .bind(user_id)
        .fetch_optional(&self.pool)
        .await?
        .ok_or(TextRuntimeServiceError::MissingPreset(preset_id))?;

        Ok(ModelPresetRuntimeRow {
            id: row.get("id"),
            provider: row.get("provider"),
            base_url: row.get("base_url"),
            encrypted_key: row.get("encrypted_key"),
            model_name: row.get("model_name"),
            preset_type: row.get("preset_type"),
            pricing: Pricing {
                input_price_per_million: row.get("input_price_per_million"),
                cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
                cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
                output_price_per_million: row.get("output_price_per_million"),
            },
        })
    }

    async fn load_provider_fallback_preset(
        &self,
        user_id: Uuid,
        provider: &str,
    ) -> Result<Option<ModelPresetRuntimeRow>, TextRuntimeServiceError> {
        let row = sqlx::query(
            "SELECT id, provider, base_url, encrypted_key, model_name, preset_type,
                    input_price_per_million, cache_write_input_price_per_million,
                    cache_read_input_price_per_million, output_price_per_million
             FROM model_presets
             WHERE (user_id IS NULL OR user_id = $1)
               AND provider = $2
             LIMIT 1",
        )
        .bind(user_id)
        .bind(provider)
        .fetch_optional(&self.pool)
        .await?;

        Ok(row.map(|row| ModelPresetRuntimeRow {
            id: row.get("id"),
            provider: row.get("provider"),
            base_url: row.get("base_url"),
            encrypted_key: row.get("encrypted_key"),
            model_name: row.get("model_name"),
            preset_type: row.get("preset_type"),
            pricing: Pricing {
                input_price_per_million: row.get("input_price_per_million"),
                cache_write_input_price_per_million: row.get("cache_write_input_price_per_million"),
                cache_read_input_price_per_million: row.get("cache_read_input_price_per_million"),
                output_price_per_million: row.get("output_price_per_million"),
            },
        }))
    }
}

#[async_trait]
impl TextRuntimeResolver for SqlxTextRuntimeResolver {
    async fn resolve_for_user_task(
        &self,
        user_id: Uuid,
        task_type: &str,
    ) -> Result<TextRuntimeRequest, TextRuntimeServiceError> {
        let profile_row = sqlx::query(
            "SELECT task_type, provider, model, config
             FROM user_model_profiles
             WHERE user_id = $1
               AND task_type = $2
             LIMIT 1",
        )
        .bind(user_id)
        .bind(task_type)
        .fetch_optional(&self.pool)
        .await?;

        if let Some(profile_row) = profile_row {
            let provider: String = profile_row.get("provider");
            let model: String = profile_row.get("model");
            let task_type_value: String = profile_row.get("task_type");
            let config: Option<serde_json::Value> = profile_row.get("config");

            if let Some(preset_id) = parse_model_preset_id(config.as_ref()) {
                return build_request_from_preset(
                    user_id,
                    &task_type_value,
                    self.load_preset_by_id(user_id, preset_id).await?,
                    true,
                );
            }

            let base_url = config
                .as_ref()
                .and_then(|json| json.get("base_url"))
                .and_then(serde_json::Value::as_str)
                .map(str::to_owned);

            let credential_row = sqlx::query(
                "SELECT encrypted_key
                 FROM user_provider_credentials
                 WHERE user_id = $1
                   AND provider = $2
                   AND is_valid = TRUE
                 LIMIT 1",
            )
            .bind(user_id)
            .bind(&provider)
            .fetch_optional(&self.pool)
            .await?;

            if let Some(credential_row) = credential_row {
                let encrypted_api_key: String = credential_row.get("encrypted_key");
                return Ok(TextRuntimeRequest {
                    user_id,
                    task_type: task_type_value,
                    provider,
                    model,
                    base_url,
                    encrypted_api_key,
                    pricing: TextRuntimePricing {
                        model_preset_id: None,
                        pricing: Pricing {
                            input_price_per_million: 0.0,
                            cache_write_input_price_per_million: 0.0,
                            cache_read_input_price_per_million: 0.0,
                            output_price_per_million: 0.0,
                        },
                    },
                });
            }

            if let Some(preset) = self
                .load_provider_fallback_preset(user_id, &provider)
                .await?
            {
                return build_request_from_preset(user_id, &task_type_value, preset, false);
            }

            return Err(TextRuntimeServiceError::MissingCredential { provider });
        }

        let admin_default_row = sqlx::query(
            "SELECT model_preset_id
             FROM admin_model_task_defaults
             WHERE task_type = $1
             LIMIT 1",
        )
        .bind(task_type)
        .fetch_optional(&self.pool)
        .await?
        .ok_or_else(|| TextRuntimeServiceError::MissingProfile(user_id, task_type.to_string()))?;

        let preset_id: Uuid = admin_default_row.get("model_preset_id");
        build_request_from_preset(
            user_id,
            task_type,
            self.load_preset_by_id(user_id, preset_id).await?,
            true,
        )
    }
}

pub fn resolve_text_runtime_request(
    request: TextRuntimeRequest,
    encryption_key_b64: &str,
    openai_compat_litellm_enabled: bool,
) -> Result<ResolvedTextRuntime, TextRuntimeServiceError> {
    ensure_task_capability(&request.provider, &request.task_type)?;
    let normalized_base_url = normalize_base_url(&request.provider, request.base_url.as_deref());
    let adapter_kind = resolve_adapter_kind(
        &request.provider,
        normalized_base_url.as_deref(),
        openai_compat_litellm_enabled,
    )?;
    let api_key = decrypt_api_key(&request.encrypted_api_key, encryption_key_b64)?;

    Ok(ResolvedTextRuntime {
        adapter_kind,
        provider: request.provider,
        model: request.model,
        base_url: normalized_base_url,
        api_key,
        pricing: request.pricing,
    })
}

#[derive(Debug, Deserialize)]
struct OpenAiChoiceMessage {
    content: Option<String>,
}

#[derive(Debug, Deserialize)]
struct OpenAiChoice {
    message: OpenAiChoiceMessage,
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
    completion_tokens: u32,
    #[serde(default)]
    total_tokens: u32,
    #[serde(default)]
    prompt_tokens_details: OpenAiPromptTokenDetails,
}

#[derive(Debug, Deserialize)]
struct OpenAiGenerateResponse {
    choices: Vec<OpenAiChoice>,
    #[serde(default)]
    usage: OpenAiUsage,
}

#[derive(Debug, Deserialize)]
struct GeminiPart {
    text: Option<String>,
}

#[derive(Debug, Deserialize)]
struct GeminiContent {
    parts: Vec<GeminiPart>,
}

#[derive(Debug, Deserialize)]
struct GeminiCandidate {
    content: Option<GeminiContent>,
}

#[derive(Debug, Default, Deserialize)]
struct GeminiUsageMetadata {
    #[serde(default, rename = "promptTokenCount", alias = "prompt_token_count")]
    prompt_token_count: u32,
    #[serde(
        default,
        rename = "candidatesTokenCount",
        alias = "candidates_token_count"
    )]
    candidates_token_count: u32,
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
struct GeminiGenerateResponse {
    #[serde(default)]
    candidates: Vec<GeminiCandidate>,
    #[serde(default, rename = "usageMetadata")]
    usage_metadata: GeminiUsageMetadata,
}

#[derive(Debug, Deserialize)]
struct ClaudeContentBlock {
    #[serde(rename = "type")]
    kind: String,
    text: Option<String>,
}

#[derive(Debug, Default, Deserialize)]
struct ClaudeUsage {
    #[serde(default)]
    input_tokens: u32,
    #[serde(default)]
    output_tokens: u32,
    #[serde(default)]
    cache_creation_input_tokens: u32,
    #[serde(default)]
    cache_read_input_tokens: u32,
}

#[derive(Debug, Deserialize)]
struct ClaudeGenerateResponse {
    #[serde(default)]
    content: Vec<ClaudeContentBlock>,
    #[serde(default)]
    usage: ClaudeUsage,
}

fn openai_generate_url(base_url: Option<&str>) -> String {
    format!(
        "{}/chat/completions",
        base_url
            .unwrap_or(DEFAULT_OPENAI_BASE_URL)
            .trim_end_matches('/'),
    )
}

fn gemini_generate_url(base_url: Option<&str>, model: &str) -> String {
    let normalized_model = model.trim().trim_start_matches("models/");
    format!(
        "{}/{}:generateContent",
        base_url
            .unwrap_or(DEFAULT_GEMINI_BASE_URL)
            .trim_end_matches('/'),
        normalized_model,
    )
}

fn claude_generate_url(base_url: Option<&str>) -> String {
    format!(
        "{}/v1/messages",
        base_url
            .unwrap_or(DEFAULT_CLAUDE_BASE_URL)
            .trim_end_matches('/'),
    )
}

fn image_data_url(image: &TextRuntimeImage) -> String {
    format!("data:{};base64,{}", image.media_type, image.data)
}

fn openai_messages_payload(prompt: &str, images: &[TextRuntimeImage]) -> serde_json::Value {
    if images.is_empty() {
        return serde_json::json!([{"role": "user", "content": prompt}]);
    }
    let mut content = vec![serde_json::json!({"type": "text", "text": prompt})];
    content.extend(images.iter().map(|image| {
        serde_json::json!({
            "type": "image_url",
            "image_url": {"url": image_data_url(image)}
        })
    }));
    serde_json::json!([{"role": "user", "content": content}])
}

fn resolve_openai_reasoning_effort(
    model: &str,
    reasoning_effort: Option<&str>,
    enable_thinking: bool,
) -> Result<Option<String>, TextRuntimeError> {
    if let Some(reasoning_effort) = reasoning_effort {
        return match reasoning_effort {
            "low" | "medium" | "high" => Ok(Some(reasoning_effort.to_string())),
            invalid => Err(TextRuntimeError::InvalidReasoningEffort(
                invalid.to_string(),
            )),
        };
    }
    if !enable_thinking {
        return Ok(None);
    }

    let normalized_model = model.to_ascii_lowercase();
    if normalized_model.starts_with("gpt-5-pro") {
        return Ok(Some("high".to_string()));
    }
    if ["gpt-5.1", "gpt-5", "o1", "o3", "o4"]
        .iter()
        .any(|prefix| normalized_model.starts_with(prefix))
    {
        return Ok(Some("medium".to_string()));
    }
    Ok(None)
}

fn openai_generate_payload(
    resolved: &ResolvedTextRuntime,
    prompt: &str,
    images: &[TextRuntimeImage],
    max_tokens: u32,
    temperature: f64,
    reasoning_effort: Option<&str>,
    enable_thinking: bool,
) -> Result<serde_json::Value, TextRuntimeError> {
    let mut payload = serde_json::json!({
        "model": resolved.model,
        "messages": openai_messages_payload(prompt, images),
        "temperature": temperature,
    });
    if resolved.adapter_kind == AdapterKind::OfficialOpenAi {
        payload["max_completion_tokens"] = serde_json::json!(max_tokens);
    } else {
        payload["max_tokens"] = serde_json::json!(max_tokens);
    }
    if let Some(reasoning_effort) =
        resolve_openai_reasoning_effort(&resolved.model, reasoning_effort, enable_thinking)?
    {
        payload["reasoning_effort"] = serde_json::json!(reasoning_effort);
    }
    Ok(payload)
}

fn gemini_parts_payload(prompt: &str, images: &[TextRuntimeImage]) -> serde_json::Value {
    let mut parts = vec![serde_json::json!({"text": prompt})];
    parts.extend(images.iter().map(|image| {
        serde_json::json!({
            "inlineData": {
                "mimeType": image.media_type,
                "data": image.data,
            }
        })
    }));
    serde_json::Value::Array(parts)
}

fn claude_messages_payload(prompt: &str, images: &[TextRuntimeImage]) -> serde_json::Value {
    if images.is_empty() {
        return serde_json::json!([{"role": "user", "content": prompt}]);
    }
    let mut content = vec![serde_json::json!({"type": "text", "text": prompt})];
    content.extend(images.iter().map(|image| {
        serde_json::json!({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": image.media_type,
                "data": image.data,
            }
        })
    }));
    serde_json::json!([{"role": "user", "content": content}])
}

async fn parse_http_error(response: reqwest::Response) -> TextRuntimeError {
    let status = response.status().as_u16();
    let body = response
        .text()
        .await
        .unwrap_or_else(|_| "<unreadable-body>".to_string());
    TextRuntimeError::HttpStatus { status, body }
}

pub async fn execute_text_runtime(
    client: &Client,
    resolved: ResolvedTextRuntime,
    prompt: &str,
    max_tokens: u32,
    temperature: f64,
    reasoning_effort: Option<&str>,
    enable_thinking: bool,
) -> Result<ExecutedTextRuntime, TextRuntimeServiceError> {
    execute_text_runtime_with_images(
        client,
        resolved,
        prompt,
        &[],
        max_tokens,
        temperature,
        reasoning_effort,
        enable_thinking,
    )
    .await
}

pub async fn execute_text_runtime_with_images(
    client: &Client,
    resolved: ResolvedTextRuntime,
    prompt: &str,
    images: &[TextRuntimeImage],
    max_tokens: u32,
    temperature: f64,
    reasoning_effort: Option<&str>,
    enable_thinking: bool,
) -> Result<ExecutedTextRuntime, TextRuntimeServiceError> {
    if (reasoning_effort.is_some() || enable_thinking)
        && !matches!(
            resolved.adapter_kind,
            AdapterKind::OfficialOpenAi | AdapterKind::OpenAiCompat
        )
    {
        return Err(
            TextRuntimeError::UnsupportedReasoningAdapter(resolved.adapter_kind.as_str()).into(),
        );
    }

    let response = match resolved.adapter_kind {
        AdapterKind::OfficialOpenAi | AdapterKind::OpenAiCompat => {
            let payload = openai_generate_payload(
                &resolved,
                prompt,
                images,
                max_tokens,
                temperature,
                reasoning_effort,
                enable_thinking,
            )?;
            let response = client
                .post(openai_generate_url(resolved.base_url.as_deref()))
                .bearer_auth(&resolved.api_key)
                .json(&payload)
                .send()
                .await
                .map_err(TextRuntimeError::from)?;
            if !response.status().is_success() {
                return Err(parse_http_error(response).await.into());
            }
            let payload: OpenAiGenerateResponse =
                response.json().await.map_err(TextRuntimeError::from)?;
            let content = payload
                .choices
                .into_iter()
                .next()
                .and_then(|choice| choice.message.content)
                .filter(|value| !value.trim().is_empty())
                .ok_or(TextRuntimeError::MissingContent)?;
            TextRuntimeResponse {
                provider: resolved.provider.clone(),
                model: resolved.model.clone(),
                content,
                prompt_tokens: payload.usage.prompt_tokens,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: payload.usage.prompt_tokens_details.cached_tokens,
                completion_tokens: payload.usage.completion_tokens,
                total_tokens: payload.usage.total_tokens,
            }
        }
        AdapterKind::OpenAiCompatLiteLlm => {
            return Err(
                TextRuntimeError::UnsupportedAdapter(resolved.adapter_kind.as_str()).into(),
            );
        }
        AdapterKind::Gemini => {
            let response = client
                .post(gemini_generate_url(
                    resolved.base_url.as_deref(),
                    &resolved.model,
                ))
                .header("x-goog-api-key", &resolved.api_key)
                .json(&serde_json::json!({
                    "contents": [{
                        "role": "user",
                        "parts": gemini_parts_payload(prompt, images)
                    }],
                    "generationConfig": {
                        "temperature": temperature,
                        "maxOutputTokens": max_tokens,
                        "topP": 1.0
                    }
                }))
                .send()
                .await
                .map_err(TextRuntimeError::from)?;
            if !response.status().is_success() {
                return Err(parse_http_error(response).await.into());
            }
            let payload: GeminiGenerateResponse =
                response.json().await.map_err(TextRuntimeError::from)?;
            let content = payload
                .candidates
                .into_iter()
                .next()
                .and_then(|candidate| candidate.content)
                .map(|content| {
                    content
                        .parts
                        .into_iter()
                        .filter_map(|part| part.text)
                        .collect::<Vec<_>>()
                        .join("")
                })
                .filter(|value| !value.trim().is_empty())
                .ok_or(TextRuntimeError::MissingContent)?;
            TextRuntimeResponse {
                provider: resolved.provider.clone(),
                model: resolved.model.clone(),
                content,
                prompt_tokens: payload.usage_metadata.prompt_token_count,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: payload.usage_metadata.cached_content_token_count,
                completion_tokens: payload.usage_metadata.candidates_token_count,
                total_tokens: payload.usage_metadata.total_token_count,
            }
        }
        AdapterKind::Claude => {
            let response = client
                .post(claude_generate_url(resolved.base_url.as_deref()))
                .header("x-api-key", &resolved.api_key)
                .header("anthropic-version", CLAUDE_API_VERSION)
                .json(&serde_json::json!({
                    "model": resolved.model,
                    "messages": claude_messages_payload(prompt, images),
                    "temperature": temperature,
                    "top_p": 1.0,
                    "max_tokens": max_tokens,
                }))
                .send()
                .await
                .map_err(TextRuntimeError::from)?;
            if !response.status().is_success() {
                return Err(parse_http_error(response).await.into());
            }
            let payload: ClaudeGenerateResponse =
                response.json().await.map_err(TextRuntimeError::from)?;
            let content = payload
                .content
                .into_iter()
                .filter(|block| block.kind == "text")
                .filter_map(|block| block.text)
                .collect::<Vec<_>>()
                .join("");
            if content.trim().is_empty() {
                return Err(TextRuntimeError::MissingContent.into());
            }
            TextRuntimeResponse {
                provider: resolved.provider.clone(),
                model: resolved.model.clone(),
                content,
                prompt_tokens: payload.usage.input_tokens
                    + payload.usage.cache_creation_input_tokens
                    + payload.usage.cache_read_input_tokens,
                cache_write_prompt_tokens: payload.usage.cache_creation_input_tokens,
                cache_read_prompt_tokens: payload.usage.cache_read_input_tokens,
                completion_tokens: payload.usage.output_tokens,
                total_tokens: payload.usage.input_tokens
                    + payload.usage.cache_creation_input_tokens
                    + payload.usage.cache_read_input_tokens
                    + payload.usage.output_tokens,
            }
        }
        AdapterKind::NovelAi => {
            return Err(
                TextRuntimeError::UnsupportedAdapter(resolved.adapter_kind.as_str()).into(),
            );
        }
    };

    Ok(ExecutedTextRuntime { resolved, response })
}

#[cfg(test)]
mod tests {
    use uuid::Uuid;

    use super::{
        TextRuntimeImage, TextRuntimePricing, TextRuntimeRequest, claude_messages_payload,
        gemini_parts_payload, openai_generate_payload, openai_messages_payload,
        resolve_openai_reasoning_effort, resolve_text_runtime_request,
    };
    use crate::model_policy::AdapterKind;

    fn sample_request(
        provider: &str,
        model: &str,
        task_type: &str,
        base_url: Option<&str>,
    ) -> TextRuntimeRequest {
        TextRuntimeRequest {
            user_id: Uuid::new_v4(),
            task_type: task_type.to_string(),
            provider: provider.to_string(),
            model: model.to_string(),
            base_url: base_url.map(str::to_owned),
            encrypted_api_key: blackbox_auth::encrypt_api_key(
                "sk-test",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            )
            .expect("encrypt should succeed"),
            pricing: TextRuntimePricing {
                model_preset_id: None,
                pricing: crate::model_policy::Pricing {
                    input_price_per_million: 0.0,
                    cache_write_input_price_per_million: 0.0,
                    cache_read_input_price_per_million: 0.0,
                    output_price_per_million: 0.0,
                },
            },
        }
    }

    #[test]
    fn resolve_text_runtime_decrypts_key_and_normalizes_base_url() {
        let resolved = resolve_text_runtime_request(
            sample_request(
                "openai",
                "gpt-4o-mini",
                "main_chat",
                Some("https://api.deepseek.com"),
            ),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .expect("resolve should succeed");

        assert_eq!(resolved.adapter_kind, AdapterKind::OpenAiCompat);
        assert_eq!(
            resolved.base_url.as_deref(),
            Some("https://api.deepseek.com/v1")
        );
        assert_eq!(resolved.api_key, "sk-test");
    }

    #[test]
    fn resolve_text_runtime_rejects_image_only_provider() {
        let err = resolve_text_runtime_request(
            sample_request("novelai", "nai-diffusion", "main_chat", None),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .expect_err("novelai main_chat should fail");

        assert!(matches!(
            err,
            super::TextRuntimeServiceError::ModelPolicy(_)
        ));
    }

    #[test]
    fn resolve_text_runtime_allows_vision_task_for_text_preset() {
        let resolved = resolve_text_runtime_request(
            sample_request("openai", "gpt-4o", "vision", None),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .expect("vision should use text-capable model policy");

        assert_eq!(resolved.adapter_kind, AdapterKind::OfficialOpenAi);
        assert_eq!(resolved.api_key, "sk-test");
    }

    #[test]
    fn vision_payloads_encode_base64_image_for_supported_adapters() {
        let images = [TextRuntimeImage {
            media_type: "image/png".to_string(),
            data: "iVBORw0KGgo=".to_string(),
        }];

        let openai = openai_messages_payload("describe", &images);
        assert_eq!(openai[0]["content"][0]["text"], "describe");
        assert_eq!(
            openai[0]["content"][1]["image_url"]["url"],
            "data:image/png;base64,iVBORw0KGgo="
        );

        let gemini = gemini_parts_payload("describe", &images);
        assert_eq!(gemini[0]["text"], "describe");
        assert_eq!(gemini[1]["inlineData"]["mimeType"], "image/png");
        assert_eq!(gemini[1]["inlineData"]["data"], "iVBORw0KGgo=");

        let claude = claude_messages_payload("describe", &images);
        assert_eq!(claude[0]["content"][0]["text"], "describe");
        assert_eq!(claude[0]["content"][1]["source"]["type"], "base64");
        assert_eq!(claude[0]["content"][1]["source"]["media_type"], "image/png");
    }

    #[test]
    fn openai_payload_forwards_explicit_high_reasoning_effort() {
        let resolved = resolve_text_runtime_request(
            sample_request(
                "openai",
                "gpt-5.6-terra",
                "main_chat",
                Some("https://example.com"),
            ),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .expect("runtime request should resolve");

        let payload = openai_generate_payload(
            &resolved,
            "Reply with OK",
            &[],
            128,
            0.7,
            Some("high"),
            true,
        )
        .expect("payload should materialize");

        assert_eq!(payload["model"], "gpt-5.6-terra");
        assert_eq!(payload["max_tokens"], 128);
        assert_eq!(payload["reasoning_effort"], "high");
    }

    #[test]
    fn openai_thinking_defaults_gpt5_reasoning_to_medium() {
        assert_eq!(
            resolve_openai_reasoning_effort("gpt-5.6-terra", None, true)
                .expect("effort should resolve")
                .as_deref(),
            Some("medium")
        );
        assert!(resolve_openai_reasoning_effort("gpt-5.6-terra", Some("maximum"), true).is_err());
    }
}
