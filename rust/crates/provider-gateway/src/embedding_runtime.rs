use async_trait::async_trait;
use reqwest::Client;
use sqlx::{PgPool, Row};
use thiserror::Error;
use uuid::Uuid;

use blackbox_auth::{AuthCryptoError, decrypt_api_key};

use crate::embedding::{EmbeddingRuntimeError, EmbeddingRuntimeResponse, embed_text_with_reqwest};
use crate::model_policy::{
    AdapterKind, ModelPolicyError, Pricing, ensure_task_capability, normalize_base_url,
    resolve_adapter_kind,
};

const PRESET_TYPE_TEXT: &str = "text";
const PRESET_TYPE_EMBEDDING: &str = "embedding";
const PRESET_TYPE_IMAGE_GENERATION: &str = "image_generation";
const PRESET_TYPE_RERANK: &str = "rerank";

#[derive(Debug, Clone, PartialEq)]
pub struct EmbeddingRuntimePricing {
    pub model_preset_id: Option<Uuid>,
    pub pricing: Pricing,
}

#[derive(Debug, Clone, PartialEq)]
pub struct EmbeddingRuntimeRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub task_type: String,
    pub provider: String,
    pub model: String,
    pub base_url: Option<String>,
    pub encrypted_api_key: String,
    pub pricing: EmbeddingRuntimePricing,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ResolvedEmbeddingRuntime {
    pub adapter_kind: AdapterKind,
    pub provider: String,
    pub model: String,
    pub base_url: Option<String>,
    pub api_key: String,
    pub pricing: EmbeddingRuntimePricing,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ExecutedEmbeddingRuntime {
    pub resolved: ResolvedEmbeddingRuntime,
    pub response: EmbeddingRuntimeResponse,
}

#[derive(Debug, Error)]
pub enum EmbeddingRuntimeServiceError {
    #[error(transparent)]
    Sqlx(#[from] sqlx::Error),
    #[error(transparent)]
    Crypto(#[from] AuthCryptoError),
    #[error(transparent)]
    ModelPolicy(#[from] ModelPolicyError),
    #[error(transparent)]
    Runtime(#[from] EmbeddingRuntimeError),
    #[error("no embedding-capable model profile configured for user {0}")]
    MissingProfile(Uuid),
    #[error("model preset {0} not found or not accessible")]
    MissingPreset(Uuid),
    #[error("no valid provider credential for provider {provider}")]
    MissingCredential { provider: String },
    #[error("task {task_type} requires an embedding preset, got {actual_type}")]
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
        PRESET_TYPE_TEXT | "chat" | "llm" | "main_chat" => {
            infer_preset_type_from_provider_model(provider, model_name)
        }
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

fn ensure_embedding_preset_type(
    task_type: &str,
    preset_type: &str,
    provider: &str,
    model_name: &str,
) -> Result<(), EmbeddingRuntimeServiceError> {
    if task_type != "embedding" {
        return Ok(());
    }
    let actual_type = canonicalize_stored_preset_type(preset_type, provider, model_name);
    if actual_type == PRESET_TYPE_EMBEDDING {
        return Ok(());
    }
    Err(EmbeddingRuntimeServiceError::InvalidPresetType {
        task_type: task_type.to_string(),
        actual_type: actual_type.to_string(),
    })
}

fn build_request_from_preset(
    user_id: Uuid,
    task_type: &str,
    preset: ModelPresetRuntimeRow,
    include_pricing: bool,
) -> Result<EmbeddingRuntimeRequest, EmbeddingRuntimeServiceError> {
    ensure_embedding_preset_type(
        task_type,
        &preset.preset_type,
        &preset.provider,
        &preset.model_name,
    )?;
    Ok(EmbeddingRuntimeRequest {
        user_id,
        character_id: Uuid::nil(),
        task_type: task_type.to_string(),
        provider: preset.provider,
        model: preset.model_name,
        base_url: preset.base_url,
        encrypted_api_key: preset.encrypted_key,
        pricing: EmbeddingRuntimePricing {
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
pub trait EmbeddingRuntimeResolver: Send + Sync {
    async fn resolve_for_user(
        &self,
        user_id: Uuid,
    ) -> Result<EmbeddingRuntimeRequest, EmbeddingRuntimeServiceError>;
}

pub struct SqlxEmbeddingRuntimeResolver {
    pool: PgPool,
}

impl SqlxEmbeddingRuntimeResolver {
    pub fn new(pool: PgPool) -> Self {
        Self { pool }
    }

    async fn load_preset_by_id(
        &self,
        user_id: Uuid,
        preset_id: Uuid,
    ) -> Result<ModelPresetRuntimeRow, EmbeddingRuntimeServiceError> {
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
        .ok_or(EmbeddingRuntimeServiceError::MissingPreset(preset_id))?;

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
    ) -> Result<Option<ModelPresetRuntimeRow>, EmbeddingRuntimeServiceError> {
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
impl EmbeddingRuntimeResolver for SqlxEmbeddingRuntimeResolver {
    async fn resolve_for_user(
        &self,
        user_id: Uuid,
    ) -> Result<EmbeddingRuntimeRequest, EmbeddingRuntimeServiceError> {
        let task_type = "embedding";
        let profile_row = sqlx::query(
            "SELECT task_type, provider, model, config
             FROM user_model_profiles
             WHERE user_id = $1
               AND task_type = 'embedding'
             LIMIT 1",
        )
        .bind(user_id)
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
                return Ok(EmbeddingRuntimeRequest {
                    user_id,
                    character_id: Uuid::nil(),
                    task_type: task_type_value,
                    provider,
                    model,
                    base_url,
                    encrypted_api_key,
                    pricing: EmbeddingRuntimePricing {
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

            return Err(EmbeddingRuntimeServiceError::MissingCredential { provider });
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
        .ok_or(EmbeddingRuntimeServiceError::MissingProfile(user_id))?;

        let preset_id: Uuid = admin_default_row.get("model_preset_id");
        build_request_from_preset(
            user_id,
            task_type,
            self.load_preset_by_id(user_id, preset_id).await?,
            true,
        )
    }
}

pub fn resolve_embedding_runtime_request(
    request: EmbeddingRuntimeRequest,
    encryption_key_b64: &str,
    openai_compat_litellm_enabled: bool,
) -> Result<ResolvedEmbeddingRuntime, EmbeddingRuntimeServiceError> {
    ensure_task_capability(&request.provider, &request.task_type)?;
    let normalized_base_url = normalize_base_url(&request.provider, request.base_url.as_deref());
    let adapter_kind = resolve_adapter_kind(
        &request.provider,
        normalized_base_url.as_deref(),
        openai_compat_litellm_enabled,
    )?;
    let api_key = decrypt_api_key(&request.encrypted_api_key, encryption_key_b64)?;

    Ok(ResolvedEmbeddingRuntime {
        adapter_kind,
        provider: request.provider,
        model: request.model,
        base_url: normalized_base_url,
        api_key,
        pricing: request.pricing,
    })
}

pub async fn execute_embedding_runtime(
    client: &Client,
    resolved: ResolvedEmbeddingRuntime,
    text: &str,
) -> Result<ExecutedEmbeddingRuntime, EmbeddingRuntimeServiceError> {
    let response = embed_text_with_reqwest(
        client,
        resolved.adapter_kind,
        &resolved.api_key,
        &resolved.model,
        resolved.base_url.as_deref(),
        text,
    )
    .await?;

    Ok(ExecutedEmbeddingRuntime { resolved, response })
}

#[cfg(test)]
mod tests {
    use reqwest::Client;
    use uuid::Uuid;

    use super::{
        EmbeddingRuntimePricing, EmbeddingRuntimeRequest, EmbeddingRuntimeServiceError,
        execute_embedding_runtime, resolve_embedding_runtime_request,
    };
    use crate::model_policy::AdapterKind;

    #[test]
    fn canonicalize_embedding_aliases_and_infers_from_model_name() {
        assert_eq!(
            super::canonicalize_stored_preset_type("embed", "openai", "text-embedding-3-small"),
            super::PRESET_TYPE_EMBEDDING
        );
        assert_eq!(
            super::canonicalize_stored_preset_type("text", "openai", "text-embedding-3-small"),
            super::PRESET_TYPE_EMBEDDING
        );
        assert_eq!(
            super::canonicalize_stored_preset_type("text", "openai", "gpt-4o"),
            super::PRESET_TYPE_TEXT
        );
    }

    fn sample_request(
        provider: &str,
        model: &str,
        base_url: Option<&str>,
    ) -> EmbeddingRuntimeRequest {
        EmbeddingRuntimeRequest {
            user_id: Uuid::new_v4(),
            character_id: Uuid::new_v4(),
            task_type: "embedding".to_string(),
            provider: provider.to_string(),
            model: model.to_string(),
            base_url: base_url.map(str::to_owned),
            encrypted_api_key: blackbox_auth::encrypt_api_key(
                "sk-test",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            )
            .expect("encrypt should succeed"),
            pricing: EmbeddingRuntimePricing {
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
    fn resolve_embedding_runtime_decrypts_key_and_normalizes_base_url() {
        let resolved = resolve_embedding_runtime_request(
            sample_request(
                "openai",
                "text-embedding-3-small",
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
    fn resolve_embedding_runtime_rejects_non_embedding_providers() {
        let err = resolve_embedding_runtime_request(
            sample_request("claude", "claude-3-7-sonnet", None),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            false,
        )
        .expect_err("claude embedding should fail");

        assert!(matches!(err, EmbeddingRuntimeServiceError::ModelPolicy(_)));
    }

    #[tokio::test]
    async fn execute_embedding_runtime_surfaces_runtime_error() {
        let resolved = resolve_embedding_runtime_request(
            sample_request(
                "openai",
                "text-embedding-3-small",
                Some("https://api.deepseek.com"),
            ),
            "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            true,
        )
        .expect("resolve should succeed");
        let client = Client::new();
        let err = execute_embedding_runtime(&client, resolved, "hello")
            .await
            .expect_err("litellm compat should stay unsupported");

        assert!(matches!(err, EmbeddingRuntimeServiceError::Runtime(_)));
    }
}
