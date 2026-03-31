use serde::{Deserialize, Serialize};

const VALID_PRESET_TYPES: [&str; 4] = ["embedding", "image_generation", "rerank", "text"];
const IMAGE_MODEL_HINTS: [&str; 6] = [
    "dall-e",
    "dalle",
    "diffusion",
    "stable-diffusion",
    "sdxl",
    "flux",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetRequestFilterCase {
    pub name: String,
    pub input: String,
    pub expected: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetStoredTypeCase {
    pub name: String,
    pub preset_type: Option<String>,
    pub provider: String,
    pub model_name: String,
    pub expected: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetInvalidRequestFilterContract {
    pub input: String,
    pub message_contains: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetContracts {
    pub request_filter_cases: Vec<ModelPresetRequestFilterCase>,
    pub stored_type_cases: Vec<ModelPresetStoredTypeCase>,
    pub invalid_request_filter: ModelPresetInvalidRequestFilterContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetRequestFilterRequest {
    pub preset_type: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetRequestFilterResponseContract {
    pub preset_type: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetCanonicalizeRequest {
    pub preset_type: Option<String>,
    pub provider: String,
    pub model_name: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModelPresetCanonicalizeResponseContract {
    pub canonical_preset_type: String,
}

pub fn model_preset_contracts() -> ModelPresetContracts {
    ModelPresetContracts {
        request_filter_cases: vec![
            ModelPresetRequestFilterCase {
                name: "legacy_image_alias".to_string(),
                input: "image".to_string(),
                expected: "image_generation".to_string(),
            },
            ModelPresetRequestFilterCase {
                name: "embedding_alias".to_string(),
                input: "embeddings".to_string(),
                expected: "embedding".to_string(),
            },
            ModelPresetRequestFilterCase {
                name: "rerank_passthrough".to_string(),
                input: "rerank".to_string(),
                expected: "rerank".to_string(),
            },
        ],
        stored_type_cases: vec![
            ModelPresetStoredTypeCase {
                name: "novelai_text_infers_image_generation".to_string(),
                preset_type: Some("text".to_string()),
                provider: "novelai".to_string(),
                model_name: "nai-diffusion-4-5-full".to_string(),
                expected: "image_generation".to_string(),
            },
            ModelPresetStoredTypeCase {
                name: "embedding_alias_canonicalizes".to_string(),
                preset_type: Some("embed".to_string()),
                provider: "openai".to_string(),
                model_name: "text-embedding-3-large".to_string(),
                expected: "embedding".to_string(),
            },
            ModelPresetStoredTypeCase {
                name: "rerank_alias_canonicalizes".to_string(),
                preset_type: Some("memory_rerank".to_string()),
                provider: "openai".to_string(),
                model_name: "rerank-1".to_string(),
                expected: "rerank".to_string(),
            },
            ModelPresetStoredTypeCase {
                name: "chat_text_stays_text".to_string(),
                preset_type: Some("text".to_string()),
                provider: "openai".to_string(),
                model_name: "gpt-4o-mini".to_string(),
                expected: "text".to_string(),
            },
        ],
        invalid_request_filter: ModelPresetInvalidRequestFilterContract {
            input: "bogus".to_string(),
            message_contains: "Invalid preset_type.".to_string(),
        },
    }
}

fn canonicalize_type_label(raw: Option<&str>) -> Option<String> {
    let normalized = raw
        .unwrap_or_default()
        .trim()
        .to_lowercase()
        .replace('-', "_");
    match normalized.as_str() {
        "embedding" | "image_generation" | "rerank" | "text" => Some(normalized),
        "embed" | "embeddings" => Some("embedding".to_string()),
        "image" | "images" | "img" | "image_gen" | "imagegen" | "image-generation" => {
            Some("image_generation".to_string())
        }
        "chat" | "llm" | "main_chat" => Some("text".to_string()),
        "reranker" | "memory_rerank" => Some("rerank".to_string()),
        _ => None,
    }
}

fn infer_type_from_provider_model(provider: &str, model_name: &str) -> &'static str {
    let provider_key = provider.trim().to_lowercase();
    let model_key = model_name.trim().to_lowercase();

    if provider_key == "novelai" {
        return "image_generation";
    }
    if model_key.contains("embedding") || model_key.starts_with("text-embedding") {
        return "embedding";
    }
    if IMAGE_MODEL_HINTS
        .iter()
        .any(|hint| model_key.contains(hint))
    {
        return "image_generation";
    }
    "text"
}

pub fn resolve_model_preset_request_filter(raw: &str) -> Result<String, String> {
    canonicalize_type_label(Some(raw)).ok_or_else(|| {
        format!(
            "Invalid preset_type. Must be one of: {:?}",
            VALID_PRESET_TYPES
        )
    })
}

pub fn canonicalize_model_preset_type(
    raw: Option<&str>,
    provider: &str,
    model_name: &str,
) -> String {
    let normalized = raw
        .unwrap_or_default()
        .trim()
        .to_lowercase()
        .replace('-', "_");
    let canonical = canonicalize_type_label(raw);
    if let Some(canonical) = canonical
        && normalized != "text"
    {
        return canonical;
    }
    infer_type_from_provider_model(provider, model_name).to_string()
}

pub fn materialize_model_preset_request_filter(
    request: &ModelPresetRequestFilterRequest,
) -> Result<ModelPresetRequestFilterResponseContract, String> {
    Ok(ModelPresetRequestFilterResponseContract {
        preset_type: resolve_model_preset_request_filter(&request.preset_type)?,
    })
}

pub fn materialize_model_preset_canonical_type(
    request: &ModelPresetCanonicalizeRequest,
) -> ModelPresetCanonicalizeResponseContract {
    ModelPresetCanonicalizeResponseContract {
        canonical_preset_type: canonicalize_model_preset_type(
            request.preset_type.as_deref(),
            &request.provider,
            &request.model_name,
        ),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{
        ModelPresetCanonicalizeRequest, ModelPresetContracts, ModelPresetRequestFilterRequest,
        materialize_model_preset_canonical_type, materialize_model_preset_request_filter,
        model_preset_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn model_preset_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("model_preset_contracts.json"))
            .expect("fixture should exist");
        let contracts: ModelPresetContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(model_preset_contracts(), contracts);
    }

    #[test]
    fn request_filter_materialization_resolves_legacy_aliases() {
        let response = materialize_model_preset_request_filter(&ModelPresetRequestFilterRequest {
            preset_type: "image".to_string(),
        })
        .expect("filter should resolve");

        assert_eq!(response.preset_type, "image_generation");
    }

    #[test]
    fn canonicalize_materialization_infers_image_generation_for_novelai() {
        let response = materialize_model_preset_canonical_type(&ModelPresetCanonicalizeRequest {
            preset_type: Some("text".to_string()),
            provider: "novelai".to_string(),
            model_name: "nai-diffusion-4-5-full".to_string(),
        });

        assert_eq!(response.canonical_preset_type, "image_generation");
    }
}
