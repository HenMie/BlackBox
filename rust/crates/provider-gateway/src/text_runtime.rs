use async_trait::async_trait;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use sqlx::{PgPool, Row};
use thiserror::Error;
use uuid::Uuid;

use blackbox_auth::{AuthCryptoError, decrypt_api_key};

use crate::model_policy::{
    AdapterKind, ModelPolicyError, Pricing, ensure_task_capability, normalize_base_url,
    resolve_configured_adapter_kind,
};

const PRESET_TYPE_TEXT: &str = "text";
const DEFAULT_OPENAI_BASE_URL: &str = "https://api.openai.com/v1";
const DEFAULT_GEMINI_BASE_URL: &str = "https://generativelanguage.googleapis.com/v1beta/models";
const DEFAULT_CLAUDE_BASE_URL: &str = "https://api.anthropic.com";
const CLAUDE_API_VERSION: &str = "2023-06-01";

#[derive(Debug, Clone, PartialEq)]
pub struct TextRuntimePricing {
    pub model_preset_id: Uuid,
    pub pricing: Pricing,
}

#[derive(Debug, Clone, PartialEq)]
pub struct TextRuntimeRequest {
    pub user_id: Uuid,
    pub task_type: String,
    pub provider: String,
    pub adapter_kind: Option<String>,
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

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct TextRuntimeGenerationOptions<'a> {
    pub max_tokens: u32,
    pub temperature: Option<f64>,
    pub top_p: Option<f64>,
    pub presence_penalty: Option<f64>,
    pub frequency_penalty: Option<f64>,
    pub seed: Option<u64>,
    pub top_k: Option<u32>,
    pub reasoning_effort: Option<&'a str>,
    pub reasoning_budget: Option<u32>,
    pub reasoning_enabled: Option<bool>,
    pub response_format: Option<&'a serde_json::Value>,
    pub parallel_tool_calls: Option<bool>,
    pub interleaved_field: Option<&'a str>,
    pub thinking_mode: &'a str,
}

#[derive(Debug, Error)]
pub enum TextRuntimeError {
    #[error("adapter {0} does not support text generation")]
    UnsupportedAdapter(&'static str),
    #[error("adapter {0} does not support reasoning")]
    UnsupportedReasoningAdapter(&'static str),
    #[error("invalid reasoning_effort '{0}'; expected a non-empty provider-supported value")]
    InvalidReasoningEffort(String),
    #[error("invalid thinking_mode '{0}'; expected auto, enabled, or disabled")]
    InvalidThinkingMode(String),
    #[error("generation parameter '{parameter}' is not supported by adapter {adapter}")]
    UnsupportedGenerationParameter {
        parameter: &'static str,
        adapter: &'static str,
    },
    #[error("http request failed: {0}")]
    Http(String),
    #[error("text generation request failed with HTTP {status}: {body}")]
    HttpStatus { status: u16, body: String },
    #[error("text generation response is missing content")]
    MissingContent,
    #[error("invalid text generation stream: {0}")]
    StreamProtocol(String),
    #[error("text generation stream ended before its completion event")]
    UnexpectedStreamEnd,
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
    adapter_kind: Option<String>,
    base_url: Option<String>,
    encrypted_key: String,
    model_name: String,
    preset_type: String,
    pricing: Pricing,
}

fn ensure_text_preset_type(
    task_type: &str,
    preset_type: &str,
) -> Result<(), TextRuntimeServiceError> {
    if preset_type == PRESET_TYPE_TEXT {
        return Ok(());
    }
    Err(TextRuntimeServiceError::InvalidPresetType {
        task_type: task_type.to_string(),
        actual_type: preset_type.to_string(),
    })
}

fn build_request_from_preset(
    user_id: Uuid,
    task_type: &str,
    preset: ModelPresetRuntimeRow,
) -> Result<TextRuntimeRequest, TextRuntimeServiceError> {
    ensure_text_preset_type(task_type, &preset.preset_type)?;
    Ok(TextRuntimeRequest {
        user_id,
        task_type: task_type.to_string(),
        provider: preset.provider,
        adapter_kind: preset.adapter_kind,
        model: preset.model_name,
        base_url: preset.base_url,
        encrypted_api_key: preset.encrypted_key,
        pricing: TextRuntimePricing {
            model_preset_id: preset.id,
            pricing: preset.pricing,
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

    async fn resolve_for_preset(
        &self,
        user_id: Uuid,
        task_type: &str,
        preset_id: Uuid,
    ) -> Result<TextRuntimeRequest, TextRuntimeServiceError> {
        let _ = (user_id, task_type);
        Err(TextRuntimeServiceError::MissingPreset(preset_id))
    }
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
        _user_id: Uuid,
        preset_id: Uuid,
    ) -> Result<ModelPresetRuntimeRow, TextRuntimeServiceError> {
        let row = sqlx::query(
            "SELECT mp.id,
                    pc.adapter_kind,
                    COALESCE(pc.provider_key, mp.provider) AS provider,
                    COALESCE(pc.base_url, mp.base_url) AS base_url,
                    COALESCE(pc.encrypted_api_key, mp.encrypted_key) AS encrypted_key,
                    mp.model_name, mp.preset_type,
                    input_price_per_million, cache_write_input_price_per_million,
                    cache_read_input_price_per_million, output_price_per_million
             FROM model_presets mp
             LEFT JOIN model_provider_configs pc ON pc.id = mp.provider_config_id
             WHERE mp.id = $1
               AND mp.user_id IS NULL
               AND mp.is_enabled = TRUE
               AND mp.is_valid = TRUE
               AND (mp.provider_config_id IS NULL OR (pc.is_enabled = TRUE AND pc.is_valid = TRUE))
               AND (mp.catalog_provider_id IS NULL OR EXISTS (
                 SELECT 1 FROM model_catalog_models catalog
                 WHERE catalog.provider_id = mp.catalog_provider_id
                   AND catalog.model_id = mp.catalog_model_id
                   AND catalog.available = TRUE
               ))
             LIMIT 1",
        )
        .bind(preset_id)
        .fetch_optional(&self.pool)
        .await?
        .ok_or(TextRuntimeServiceError::MissingPreset(preset_id))?;

        Ok(ModelPresetRuntimeRow {
            id: row.get("id"),
            provider: row.get("provider"),
            adapter_kind: row.get("adapter_kind"),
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
}

#[async_trait]
impl TextRuntimeResolver for SqlxTextRuntimeResolver {
    async fn resolve_for_preset(
        &self,
        user_id: Uuid,
        task_type: &str,
        preset_id: Uuid,
    ) -> Result<TextRuntimeRequest, TextRuntimeServiceError> {
        build_request_from_preset(
            user_id,
            task_type,
            self.load_preset_by_id(user_id, preset_id).await?,
        )
    }

    async fn resolve_for_user_task(
        &self,
        user_id: Uuid,
        task_type: &str,
    ) -> Result<TextRuntimeRequest, TextRuntimeServiceError> {
        let profile_row = sqlx::query(
            "SELECT task_type, model_preset_id,
                    selection_invalidated_at IS NOT NULL AS selection_invalidated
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
            let task_type_value: String = profile_row.get("task_type");
            let preset_id: Option<Uuid> = profile_row.get("model_preset_id");
            let selection_invalidated: bool = profile_row.get("selection_invalidated");
            if selection_invalidated {
                return Err(TextRuntimeServiceError::MissingProfile(
                    user_id,
                    task_type_value,
                ));
            }
            if let Some(preset_id) = preset_id {
                return self
                    .resolve_for_preset(user_id, &task_type_value, preset_id)
                    .await;
            }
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
    let adapter_kind = resolve_configured_adapter_kind(
        &request.provider,
        request.adapter_kind.as_deref(),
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
struct OpenAiResponsesResponse {
    #[serde(default)]
    output_text: String,
    #[serde(default)]
    usage: OpenAiResponsesUsage,
}
#[derive(Debug, Default, Deserialize)]
struct OpenAiResponsesUsage {
    #[serde(default)]
    input_tokens: u32,
    #[serde(default)]
    output_tokens: u32,
    #[serde(default)]
    total_tokens: u32,
}

#[derive(Debug, Deserialize)]
struct GeminiPart {
    text: Option<String>,
    #[serde(default)]
    thought: bool,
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
    #[serde(default, rename = "thoughtsTokenCount", alias = "thoughts_token_count")]
    thoughts_token_count: u32,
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
fn openai_responses_url(base_url: Option<&str>) -> String {
    format!(
        "{}/responses",
        base_url
            .unwrap_or(DEFAULT_OPENAI_BASE_URL)
            .trim_end_matches('/')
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
        if reasoning_effort.trim().is_empty() {
            return Err(TextRuntimeError::InvalidReasoningEffort(
                reasoning_effort.to_string(),
            ));
        }
        return Ok(Some(reasoning_effort.to_string()));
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

fn resolve_openai_reasoning_effort_with_mode(
    model: &str,
    reasoning_effort: Option<&str>,
    thinking_mode: &str,
) -> Result<Option<String>, TextRuntimeError> {
    let thinking_enabled = match thinking_mode {
        "auto" | "disabled" => false,
        "enabled" => true,
        other => return Err(TextRuntimeError::InvalidThinkingMode(other.to_string())),
    };
    resolve_openai_reasoning_effort(model, reasoning_effort, thinking_enabled)
}

fn openai_generate_payload(
    resolved: &ResolvedTextRuntime,
    prompt: &str,
    images: &[TextRuntimeImage],
    options: TextRuntimeGenerationOptions<'_>,
) -> Result<serde_json::Value, TextRuntimeError> {
    let mut payload = serde_json::json!({
        "model": resolved.model,
        "messages": openai_messages_payload(prompt, images),
    });
    if let Some(temperature) = options.temperature {
        payload["temperature"] = serde_json::json!(temperature);
    }
    if let Some(top_p) = options.top_p {
        payload["top_p"] = serde_json::json!(top_p);
    }
    if let Some(value) = options.presence_penalty {
        payload["presence_penalty"] = serde_json::json!(value);
    }
    if let Some(value) = options.frequency_penalty {
        payload["frequency_penalty"] = serde_json::json!(value);
    }
    if let Some(value) = options.seed {
        payload["seed"] = serde_json::json!(value);
    }
    if let Some(response_format) = options.response_format {
        payload["response_format"] = response_format.clone();
    }
    if let Some(parallel_tool_calls) = options.parallel_tool_calls {
        payload["parallel_tool_calls"] = serde_json::json!(parallel_tool_calls);
    }
    if options.top_k.is_some() || options.reasoning_budget.is_some() {
        return Err(TextRuntimeError::UnsupportedGenerationParameter {
            parameter: if options.top_k.is_some() {
                "top_k"
            } else {
                "reasoning_budget"
            },
            adapter: resolved.adapter_kind.as_str(),
        });
    }
    if resolved.adapter_kind == AdapterKind::OfficialOpenAi {
        payload["max_completion_tokens"] = serde_json::json!(options.max_tokens);
    } else {
        payload["max_tokens"] = serde_json::json!(options.max_tokens);
    }
    if let Some(reasoning_effort) = resolve_openai_reasoning_effort_with_mode(
        &resolved.model,
        options.reasoning_effort,
        options.thinking_mode,
    )? {
        payload["reasoning_effort"] = serde_json::json!(reasoning_effort);
    }
    Ok(payload)
}
fn openai_responses_payload(
    resolved: &ResolvedTextRuntime,
    prompt: &str,
    options: TextRuntimeGenerationOptions<'_>,
) -> Result<serde_json::Value, TextRuntimeError> {
    if options.top_p.is_some()
        || options.top_k.is_some()
        || options.response_format.is_some()
        || options.parallel_tool_calls.is_some()
    {
        return Err(TextRuntimeError::UnsupportedGenerationParameter {
            parameter: "generation_option",
            adapter: resolved.adapter_kind.as_str(),
        });
    }
    let mut p = serde_json::json!({"model": resolved.model, "input": prompt, "max_output_tokens": options.max_tokens});
    if let Some(t) = options.temperature {
        p["temperature"] = serde_json::json!(t);
    }
    if let Some(e) = options.reasoning_effort {
        p["reasoning"] = serde_json::json!({"effort": e});
    }
    Ok(p)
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

impl From<reqwest::Error> for TextRuntimeError {
    fn from(error: reqwest::Error) -> Self {
        Self::Http(error.without_url().to_string())
    }
}

pub(crate) async fn parse_http_error(
    response: reqwest::Response,
    api_key: &str,
) -> TextRuntimeError {
    let status = response.status().as_u16();
    match response.text().await {
        Ok(body) => TextRuntimeError::HttpStatus { status, body }.redact(api_key),
        Err(error) => TextRuntimeError::from(error).redact(api_key),
    }
}

impl TextRuntimeError {
    pub(crate) fn redact(self, api_key: &str) -> Self {
        if api_key.is_empty() {
            return self;
        }
        match self {
            Self::Http(message) => Self::Http(message.replace(api_key, "[redacted]")),
            Self::HttpStatus { status, body } => Self::HttpStatus {
                status,
                body: body.replace(api_key, "[redacted]"),
            },
            Self::StreamProtocol(message) => {
                Self::StreamProtocol(message.replace(api_key, "[redacted]"))
            }
            other => other,
        }
    }
}

pub async fn execute_text_runtime_with_images(
    client: &Client,
    resolved: ResolvedTextRuntime,
    prompt: &str,
    images: &[TextRuntimeImage],
    options: TextRuntimeGenerationOptions<'_>,
) -> Result<ExecutedTextRuntime, TextRuntimeServiceError> {
    execute_text_runtime_with_images_and_thinking_mode(client, resolved, prompt, images, options)
        .await
}

pub async fn execute_text_runtime_with_thinking_mode(
    client: &Client,
    resolved: ResolvedTextRuntime,
    prompt: &str,
    options: TextRuntimeGenerationOptions<'_>,
) -> Result<ExecutedTextRuntime, TextRuntimeServiceError> {
    execute_text_runtime_with_images_and_thinking_mode(client, resolved, prompt, &[], options).await
}

#[derive(Clone, Copy)]
pub(crate) enum TextResponseMode {
    Complete,
    Stream,
}

pub(crate) fn text_generation_request(
    client: &Client,
    resolved: &ResolvedTextRuntime,
    prompt: &str,
    images: &[TextRuntimeImage],
    options: TextRuntimeGenerationOptions<'_>,
    mode: TextResponseMode,
) -> Result<reqwest::RequestBuilder, TextRuntimeError> {
    if !matches!(options.thinking_mode, "auto" | "enabled" | "disabled") {
        return Err(TextRuntimeError::InvalidThinkingMode(
            options.thinking_mode.to_string(),
        ));
    }
    let thinking_mode = match options.reasoning_enabled {
        Some(true) if options.thinking_mode == "disabled" => {
            return Err(TextRuntimeError::InvalidThinkingMode(
                "reasoning_enabled=true conflicts with thinking_mode=disabled".to_string(),
            ));
        }
        Some(false) if options.thinking_mode == "enabled" => {
            return Err(TextRuntimeError::InvalidThinkingMode(
                "reasoning_enabled=false conflicts with thinking_mode=enabled".to_string(),
            ));
        }
        Some(true) => "enabled",
        Some(false) => "disabled",
        None => options.thinking_mode,
    };
    if thinking_mode == "disabled" && options.reasoning_budget.is_some_and(|budget| budget > 0) {
        return Err(TextRuntimeError::InvalidThinkingMode(
            "reasoning_budget cannot be positive when thinking is disabled".to_string(),
        ));
    }
    let options = TextRuntimeGenerationOptions {
        thinking_mode,
        ..options
    };
    let streaming = matches!(mode, TextResponseMode::Stream);
    match resolved.adapter_kind {
        AdapterKind::OfficialOpenAi
        | AdapterKind::OpenAiCompat
        | AdapterKind::OpenAiCompatLiteLlm => {
            let mut payload = openai_generate_payload(resolved, prompt, images, options)?;
            if streaming {
                payload["stream"] = serde_json::json!(true);
                payload["stream_options"] = serde_json::json!({ "include_usage": true });
            }
            Ok(client
                .post(openai_generate_url(resolved.base_url.as_deref()))
                .bearer_auth(&resolved.api_key)
                .json(&payload))
        }
        AdapterKind::OpenAiResponses => {
            let mut payload = openai_responses_payload(resolved, prompt, options)?;
            if streaming {
                payload["stream"] = serde_json::json!(true);
            }
            Ok(client
                .post(openai_responses_url(resolved.base_url.as_deref()))
                .bearer_auth(&resolved.api_key)
                .json(&payload))
        }
        AdapterKind::Gemini => {
            let mut generation_config = serde_json::json!({
                "maxOutputTokens": options.max_tokens,
            });
            if let Some(temperature) = options.temperature {
                generation_config["temperature"] = serde_json::json!(temperature);
            }
            if let Some(top_p) = options.top_p {
                generation_config["topP"] = serde_json::json!(top_p);
            }
            if let Some(top_k) = options.top_k {
                generation_config["topK"] = serde_json::json!(top_k);
            }
            if options.reasoning_effort.is_some()
                || options.reasoning_budget.is_some()
                || options.thinking_mode != "auto"
            {
                let mut thinking_config = serde_json::json!({});
                if let Some(reasoning_effort) = options.reasoning_effort {
                    thinking_config["thinkingLevel"] = serde_json::json!(reasoning_effort);
                }
                if let Some(reasoning_budget) = options.reasoning_budget {
                    thinking_config["thinkingBudget"] = serde_json::json!(reasoning_budget);
                } else if options.thinking_mode == "enabled" {
                    thinking_config["thinkingBudget"] = serde_json::json!(-1);
                } else if options.thinking_mode == "disabled" {
                    thinking_config["thinkingBudget"] = serde_json::json!(0);
                }
                generation_config["thinkingConfig"] = thinking_config;
            }
            let action = if streaming {
                "streamGenerateContent"
            } else {
                "generateContent"
            };
            let url = gemini_generate_url(resolved.base_url.as_deref(), &resolved.model)
                .trim_end_matches("generateContent")
                .to_owned()
                + action;
            let request = client
                .post(url)
                .header("x-goog-api-key", &resolved.api_key)
                .json(&serde_json::json!({
                    "contents": [{ "role": "user", "parts": gemini_parts_payload(prompt, images) }],
                    "generationConfig": generation_config
                }));
            Ok(if streaming {
                request.query(&[("alt", "sse")])
            } else {
                request
            })
        }
        AdapterKind::Claude => {
            let mut payload = serde_json::json!({
                "model": resolved.model,
                "messages": claude_messages_payload(prompt, images),
                "max_tokens": options.max_tokens,
            });
            if let Some(temperature) = options.temperature {
                payload["temperature"] = serde_json::json!(temperature);
            }
            if let Some(top_p) = options.top_p {
                payload["top_p"] = serde_json::json!(top_p);
            }
            if options.top_k.is_some()
                || options.response_format.is_some()
                || options.parallel_tool_calls.is_some()
                || options.reasoning_budget.is_some()
            {
                return Err(TextRuntimeError::UnsupportedGenerationParameter {
                    parameter: if options.top_k.is_some() {
                        "top_k"
                    } else if options.reasoning_budget.is_some() {
                        "reasoning_budget"
                    } else if options.response_format.is_some() {
                        "response_format"
                    } else {
                        "parallel_tool_calls"
                    },
                    adapter: resolved.adapter_kind.as_str(),
                });
            }
            if let Some(reasoning_effort) = options.reasoning_effort {
                payload["output_config"] = serde_json::json!({"effort": reasoning_effort});
            }
            if options.thinking_mode == "enabled" {
                payload["thinking"] = serde_json::json!({"type": "adaptive"});
            } else if options.thinking_mode == "disabled" {
                payload["thinking"] = serde_json::json!({"type": "disabled"});
            }
            if streaming {
                payload["stream"] = serde_json::json!(true);
            }
            Ok(client
                .post(claude_generate_url(resolved.base_url.as_deref()))
                .header("x-api-key", &resolved.api_key)
                .header("anthropic-version", CLAUDE_API_VERSION)
                .json(&payload))
        }
        AdapterKind::NovelAi => Err(TextRuntimeError::UnsupportedAdapter(
            resolved.adapter_kind.as_str(),
        )),
    }
}

fn checked_usage_sum(left: u32, right: u32) -> Result<u32, TextRuntimeError> {
    left.checked_add(right)
        .ok_or_else(|| TextRuntimeError::StreamProtocol("provider token usage overflow".into()))
}

async fn execute_text_runtime_with_images_and_thinking_mode(
    client: &Client,
    resolved: ResolvedTextRuntime,
    prompt: &str,
    images: &[TextRuntimeImage],
    options: TextRuntimeGenerationOptions<'_>,
) -> Result<ExecutedTextRuntime, TextRuntimeServiceError> {
    let response = text_generation_request(
        client,
        &resolved,
        prompt,
        images,
        options,
        TextResponseMode::Complete,
    )?
    .send()
    .await
    .map_err(|error| TextRuntimeError::from(error).redact(&resolved.api_key))?;
    if !response.status().is_success() {
        return Err(parse_http_error(response, &resolved.api_key).await.into());
    }
    let response = match resolved.adapter_kind {
        AdapterKind::OfficialOpenAi
        | AdapterKind::OpenAiCompat
        | AdapterKind::OpenAiCompatLiteLlm => {
            let payload: OpenAiGenerateResponse = response
                .json()
                .await
                .map_err(|error| TextRuntimeError::from(error).redact(&resolved.api_key))?;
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
        AdapterKind::OpenAiResponses => {
            let payload: OpenAiResponsesResponse = response
                .json()
                .await
                .map_err(|error| TextRuntimeError::from(error).redact(&resolved.api_key))?;
            TextRuntimeResponse {
                provider: resolved.provider.clone(),
                model: resolved.model.clone(),
                content: payload.output_text,
                prompt_tokens: payload.usage.input_tokens,
                cache_write_prompt_tokens: 0,
                cache_read_prompt_tokens: 0,
                completion_tokens: payload.usage.output_tokens,
                total_tokens: payload.usage.total_tokens,
            }
        }
        AdapterKind::Gemini => {
            let payload: GeminiGenerateResponse = response
                .json()
                .await
                .map_err(|error| TextRuntimeError::from(error).redact(&resolved.api_key))?;
            let content = payload
                .candidates
                .into_iter()
                .next()
                .and_then(|candidate| candidate.content)
                .map(|content| {
                    content
                        .parts
                        .into_iter()
                        .filter(|part| !part.thought)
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
                completion_tokens: checked_usage_sum(
                    payload.usage_metadata.candidates_token_count,
                    payload.usage_metadata.thoughts_token_count,
                )?,
                total_tokens: payload.usage_metadata.total_token_count,
            }
        }
        AdapterKind::Claude => {
            let payload: ClaudeGenerateResponse = response
                .json()
                .await
                .map_err(|error| TextRuntimeError::from(error).redact(&resolved.api_key))?;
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
            let prompt_tokens = checked_usage_sum(
                checked_usage_sum(
                    payload.usage.input_tokens,
                    payload.usage.cache_creation_input_tokens,
                )?,
                payload.usage.cache_read_input_tokens,
            )?;
            let total_tokens = checked_usage_sum(prompt_tokens, payload.usage.output_tokens)?;
            TextRuntimeResponse {
                provider: resolved.provider.clone(),
                model: resolved.model.clone(),
                content,
                prompt_tokens,
                cache_write_prompt_tokens: payload.usage.cache_creation_input_tokens,
                cache_read_prompt_tokens: payload.usage.cache_read_input_tokens,
                completion_tokens: payload.usage.output_tokens,
                total_tokens,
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
        TextResponseMode, TextRuntimeError, TextRuntimeGenerationOptions, TextRuntimeImage,
        TextRuntimePricing, TextRuntimeRequest, claude_messages_payload, gemini_parts_payload,
        openai_generate_payload, openai_messages_payload, resolve_openai_reasoning_effort,
        resolve_text_runtime_request, text_generation_request,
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
            adapter_kind: None,
            model: model.to_string(),
            base_url: base_url.map(str::to_owned),
            encrypted_api_key: blackbox_auth::encrypt_api_key(
                "sk-test",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            )
            .expect("encrypt should succeed"),
            pricing: TextRuntimePricing {
                model_preset_id: Uuid::new_v4(),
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
            TextRuntimeGenerationOptions {
                max_tokens: 128,
                temperature: Some(0.7),
                top_p: Some(0.9),
                presence_penalty: None,
                frequency_penalty: None,
                seed: None,
                top_k: None,
                reasoning_budget: None,
                reasoning_enabled: None,
                response_format: None,
                parallel_tool_calls: None,
                interleaved_field: None,
                reasoning_effort: Some("high"),
                thinking_mode: "auto",
            },
        )
        .expect("payload should materialize");

        assert_eq!(payload["model"], "gpt-5.6-terra");
        assert_eq!(payload["max_tokens"], 128);
        assert_eq!(payload["top_p"], 0.9);
        assert_eq!(payload["reasoning_effort"], "high");
    }

    #[test]
    fn openai_payload_forwards_response_format_and_parallel_tools() {
        let resolved = resolve_text_runtime_request(
            sample_request("openai", "gpt-4o", "main_chat", Some("https://example.com")),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .unwrap();
        let format = serde_json::json!({"type": "json_schema", "json_schema": {"name": "answer"}});
        let payload = openai_generate_payload(
            &resolved,
            "Reply",
            &[],
            TextRuntimeGenerationOptions {
                max_tokens: 64,
                temperature: None,
                top_p: None,
                presence_penalty: None,
                frequency_penalty: None,
                seed: None,
                top_k: None,
                reasoning_effort: None,
                reasoning_budget: None,
                reasoning_enabled: None,
                response_format: Some(&format),
                parallel_tool_calls: Some(false),
                interleaved_field: None,
                thinking_mode: "auto",
            },
        )
        .unwrap();
        assert_eq!(payload["response_format"], format);
        assert_eq!(payload["parallel_tool_calls"], false);
    }

    #[test]
    fn gemini_payload_maps_top_k_and_reasoning_budget() {
        let resolved = resolve_text_runtime_request(
            sample_request("gemini", "gemini-2.5-flash", "main_chat", None),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .unwrap();
        let request = text_generation_request(
            &reqwest::Client::new(),
            &resolved,
            "Reply",
            &[],
            TextRuntimeGenerationOptions {
                max_tokens: 64,
                temperature: None,
                top_p: None,
                presence_penalty: None,
                frequency_penalty: None,
                seed: None,
                top_k: Some(40),
                reasoning_effort: None,
                reasoning_budget: Some(1024),
                reasoning_enabled: None,
                response_format: None,
                parallel_tool_calls: None,
                interleaved_field: None,
                thinking_mode: "auto",
            },
            TextResponseMode::Complete,
        )
        .unwrap()
        .build()
        .unwrap();
        let payload: serde_json::Value =
            serde_json::from_slice(request.body().unwrap().as_bytes().unwrap()).unwrap();
        assert_eq!(payload["generationConfig"]["topK"], 40);
        assert_eq!(
            payload["generationConfig"]["thinkingConfig"]["thinkingBudget"],
            1024
        );
    }

    #[test]
    fn gemini_payload_preserves_explicit_reasoning_budget_when_thinking_is_enabled() {
        let resolved = resolve_text_runtime_request(
            sample_request("gemini", "gemini-2.5-flash", "main_chat", None),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .unwrap();
        let request = text_generation_request(
            &reqwest::Client::new(),
            &resolved,
            "Reply",
            &[],
            TextRuntimeGenerationOptions {
                max_tokens: 64,
                temperature: None,
                top_p: None,
                presence_penalty: None,
                frequency_penalty: None,
                seed: None,
                top_k: Some(40),
                reasoning_effort: None,
                reasoning_budget: Some(1024),
                reasoning_enabled: Some(true),
                response_format: None,
                parallel_tool_calls: None,
                interleaved_field: None,
                thinking_mode: "auto",
            },
            TextResponseMode::Complete,
        )
        .unwrap()
        .build()
        .unwrap();
        let payload: serde_json::Value =
            serde_json::from_slice(request.body().unwrap().as_bytes().unwrap()).unwrap();
        assert_eq!(
            payload["generationConfig"]["thinkingConfig"]["thinkingBudget"],
            1024
        );

        let dynamic_request = text_generation_request(
            &reqwest::Client::new(),
            &resolved,
            "Reply",
            &[],
            TextRuntimeGenerationOptions {
                max_tokens: 64,
                temperature: None,
                top_p: None,
                presence_penalty: None,
                frequency_penalty: None,
                seed: None,
                top_k: None,
                reasoning_effort: None,
                reasoning_budget: None,
                reasoning_enabled: Some(true),
                response_format: None,
                parallel_tool_calls: None,
                interleaved_field: None,
                thinking_mode: "auto",
            },
            TextResponseMode::Complete,
        )
        .unwrap()
        .build()
        .unwrap();
        let dynamic_payload: serde_json::Value =
            serde_json::from_slice(dynamic_request.body().unwrap().as_bytes().unwrap()).unwrap();
        assert_eq!(
            dynamic_payload["generationConfig"]["thinkingConfig"]["thinkingBudget"],
            -1
        );
    }

    #[test]
    fn text_generation_request_rejects_positive_reasoning_budget_when_thinking_disabled() {
        let resolved = resolve_text_runtime_request(
            sample_request("gemini", "gemini-2.5-flash", "main_chat", None),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .unwrap();
        for (reasoning_enabled, thinking_mode) in [(Some(false), "auto"), (None, "disabled")] {
            let err = text_generation_request(
                &reqwest::Client::new(),
                &resolved,
                "Reply",
                &[],
                TextRuntimeGenerationOptions {
                    max_tokens: 64,
                    temperature: None,
                    top_p: None,
                    presence_penalty: None,
                    frequency_penalty: None,
                    seed: None,
                    top_k: None,
                    reasoning_effort: None,
                    reasoning_budget: Some(1024),
                    reasoning_enabled,
                    response_format: None,
                    parallel_tool_calls: None,
                    interleaved_field: None,
                    thinking_mode,
                },
                TextResponseMode::Complete,
            )
            .unwrap_err();
            assert!(matches!(err, TextRuntimeError::InvalidThinkingMode(_)));
        }
    }

    #[test]
    fn claude_rejects_generation_parameters_without_a_silent_drop() {
        let resolved = resolve_text_runtime_request(
            sample_request("claude", "claude-3-7-sonnet", "main_chat", None),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .unwrap();
        let error = text_generation_request(
            &reqwest::Client::new(),
            &resolved,
            "Reply",
            &[],
            TextRuntimeGenerationOptions {
                max_tokens: 64,
                temperature: None,
                top_p: None,
                presence_penalty: None,
                frequency_penalty: None,
                seed: None,
                top_k: Some(1),
                reasoning_effort: None,
                reasoning_budget: None,
                reasoning_enabled: None,
                response_format: None,
                parallel_tool_calls: None,
                interleaved_field: None,
                thinking_mode: "auto",
            },
            TextResponseMode::Complete,
        )
        .unwrap_err();
        assert!(matches!(
            error,
            TextRuntimeError::UnsupportedGenerationParameter {
                parameter: "top_k",
                ..
            }
        ));
    }

    #[test]
    fn openai_thinking_defaults_gpt5_reasoning_to_medium() {
        assert_eq!(
            resolve_openai_reasoning_effort("gpt-5.6-terra", None, true)
                .expect("effort should resolve")
                .as_deref(),
            Some("medium")
        );
        assert_eq!(
            resolve_openai_reasoning_effort("gpt-5.6-terra", Some("maximum"), true)
                .expect("provider-defined effort should pass through"),
            Some("maximum".to_string())
        );
    }

    #[tokio::test]
    async fn http_runtime_error_redacts_secrets_and_strips_urls() {
        let sentinel_key = "sk-runtime-sentinel-secret-123";
        let redacted = TextRuntimeError::Http(format!(
            "connection failed while sending {sentinel_key} to upstream"
        ))
        .redact(sentinel_key)
        .to_string();
        assert!(!redacted.contains(sentinel_key));
        assert!(redacted.contains("[redacted]"));
        assert!(redacted.starts_with("http request failed: "));

        let closed_listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind closed listener");
        let closed_addr = closed_listener.local_addr().expect("closed addr");
        drop(closed_listener);

        let raw_err = reqwest::Client::builder()
            .no_proxy()
            .build()
            .expect("test client")
            .get(format!(
                "http://{closed_addr}/v1beta/models?key={sentinel_key}&debug=leak"
            ))
            .send()
            .await
            .expect_err("closed local port must fail");
        let sanitized = TextRuntimeError::from(raw_err)
            .redact(sentinel_key)
            .to_string();
        assert!(!sanitized.contains(sentinel_key));
        assert!(!sanitized.contains("?key=") && !sanitized.contains("debug=leak"));
    }

    fn loopback_test_client() -> reqwest::Client {
        reqwest::Client::builder()
            .no_proxy()
            .build()
            .expect("loopback test client")
    }

    fn basic_options() -> TextRuntimeGenerationOptions<'static> {
        TextRuntimeGenerationOptions {
            max_tokens: 128,
            temperature: Some(0.5),
            top_p: None,
            presence_penalty: None,
            frequency_penalty: None,
            seed: None,
            top_k: None,
            reasoning_effort: None,
            reasoning_budget: None,
            reasoning_enabled: None,
            response_format: None,
            parallel_tool_calls: None,
            interleaved_field: None,
            thinking_mode: "auto",
        }
    }

    async fn spawn_single_json_response_server(
        body: serde_json::Value,
    ) -> (std::net::SocketAddr, tokio::task::JoinHandle<()>) {
        use tokio::io::{AsyncReadExt, AsyncWriteExt};

        let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind loopback server");
        let addr = listener.local_addr().expect("local addr");
        let serialized = body.to_string();
        let handle = tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.expect("accept connection");
            let mut buf = [0u8; 8192];
            let count = socket.read(&mut buf).await.expect("read request");
            assert!(count > 0);
            let response = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                serialized.len(),
                serialized
            );
            socket
                .write_all(response.as_bytes())
                .await
                .expect("write response");
        });
        (addr, handle)
    }

    #[tokio::test]
    async fn openai_compat_litellm_executes_via_openai_compat_path() {
        let (addr, server) = spawn_single_json_response_server(serde_json::json!({
            "choices": [{"message": {"content": "LiteLLM reply"}}],
            "usage": {
                "prompt_tokens": 11,
                "completion_tokens": 5,
                "total_tokens": 16,
                "prompt_tokens_details": {"cached_tokens": 2}
            }
        }))
        .await;

        let resolved = resolve_text_runtime_request(
            sample_request(
                "openai",
                "deepseek-chat",
                "main_chat",
                Some(&format!("http://{addr}")),
            ),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            true,
        )
        .expect("resolve should succeed");
        assert_eq!(resolved.adapter_kind, AdapterKind::OpenAiCompatLiteLlm);

        let executed = super::execute_text_runtime_with_images(
            &loopback_test_client(),
            resolved,
            "Hello",
            &[],
            basic_options(),
        )
        .await
        .expect("OpenAiCompatLiteLlm must execute via OpenAI-compat path");

        assert_eq!(executed.response.content, "LiteLLM reply");
        assert_eq!(executed.response.prompt_tokens, 11);
        assert_eq!(executed.response.cache_read_prompt_tokens, 2);
        assert_eq!(executed.response.completion_tokens, 5);
        assert_eq!(executed.response.total_tokens, 16);
        server.await.expect("mock server should complete");
    }

    #[tokio::test]
    async fn claude_non_stream_usage_addition_handles_u32_overflow_safely() {
        for usage_payload in [
            serde_json::json!({
                "input_tokens": u32::MAX,
                "cache_creation_input_tokens": 1,
                "cache_read_input_tokens": 0,
                "output_tokens": 1
            }),
            serde_json::json!({
                "input_tokens": u32::MAX,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
                "output_tokens": 1
            }),
        ] {
            let (addr, server) = spawn_single_json_response_server(serde_json::json!({
                "content": [{"type": "text", "text": "Overflow test"}],
                "usage": usage_payload
            }))
            .await;

            let resolved = resolve_text_runtime_request(
                sample_request(
                    "claude",
                    "claude-3-7-sonnet",
                    "main_chat",
                    Some(&format!("http://{addr}")),
                ),
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
                false,
            )
            .expect("resolve should succeed");

            let err = super::execute_text_runtime_with_images(
                &loopback_test_client(),
                resolved,
                "Hello",
                &[],
                basic_options(),
            )
            .await
            .expect_err("u32::MAX usage overflow must fail cleanly without panicking");

            assert!(matches!(
                err,
                super::TextRuntimeServiceError::Runtime(TextRuntimeError::StreamProtocol(ref msg))
                    if msg.contains("overflow")
            ));
            server.await.expect("mock server should complete");
        }
    }
}
