use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PromptBlockReadResponseContract {
    pub id: String,
    pub created_at: String,
    pub updated_at: String,
    pub template_id: String,
    pub role: String,
    pub title: String,
    pub content: String,
    pub enabled: bool,
    pub order_no: i32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PromptTemplateReadResponseContract {
    pub id: String,
    pub created_at: String,
    pub updated_at: String,
    pub user_id: String,
    pub character_id: Option<String>,
    pub name: String,
    pub scope: String,
    pub is_default: bool,
    pub bound_character_count: i32,
    pub model_preset_id: Option<String>,
    pub temperature: f64,
    pub top_p: f64,
    pub max_tokens: i32,
    pub reasoning_effort: Option<String>,
    pub enable_thinking: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PromptTemplateDetailResponseContract {
    #[serde(flatten)]
    pub template: PromptTemplateReadResponseContract,
    pub blocks: Vec<PromptBlockReadResponseContract>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PromptSchemeReadResponseContract {
    pub id: String,
    pub created_at: String,
    pub updated_at: String,
    pub user_id: String,
    pub name: String,
    pub scope: String,
    pub template_id: Option<String>,
    pub model_preset_id: Option<String>,
    pub temperature: f64,
    pub top_p: f64,
    pub max_tokens: i32,
    pub reasoning_effort: Option<String>,
    pub enable_thinking: bool,
    pub is_default: bool,
    pub bound_character_count: i32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SettingsModelReadResponseContract {
    pub id: Option<String>,
    pub task_type: String,
    pub assignment_mode: String,
    pub provider: Option<String>,
    pub model: Option<String>,
    pub config: Option<Value>,
    pub effective_preset_id: Option<String>,
    pub effective_preset_name: Option<String>,
    pub admin_preset_id: Option<String>,
    pub admin_preset_name: Option<String>,
    pub is_admin_default_configured: bool,
    pub is_legacy_custom_config: bool,
    pub created_at: Option<String>,
    pub updated_at: Option<String>,
    pub warning: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PromptReadContracts {
    pub template_list_response: Vec<PromptTemplateReadResponseContract>,
    pub template_detail_response: PromptTemplateDetailResponseContract,
    pub scheme_list_response: Vec<PromptSchemeReadResponseContract>,
    pub scheme_detail_response: PromptSchemeReadResponseContract,
    pub settings_models_list_response: Vec<SettingsModelReadResponseContract>,
    pub settings_model_detail_response: SettingsModelReadResponseContract,
}

pub fn prompt_read_contracts() -> PromptReadContracts {
    let template = PromptTemplateReadResponseContract {
        id: "00000000-0000-0000-0000-000000000020".to_string(),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        user_id: "00000000-0000-0000-0000-000000000001".to_string(),
        character_id: None,
        name: "Test Template".to_string(),
        scope: "chat".to_string(),
        is_default: false,
        bound_character_count: 2,
        model_preset_id: Some("00000000-0000-0000-0000-000000000081".to_string()),
        temperature: 0.7,
        top_p: 1.0,
        max_tokens: 4096,
        reasoning_effort: Some("medium".to_string()),
        enable_thinking: false,
    };
    let block = PromptBlockReadResponseContract {
        id: "00000000-0000-0000-0000-000000000021".to_string(),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        template_id: "00000000-0000-0000-0000-000000000020".to_string(),
        role: "system".to_string(),
        title: "Persona".to_string(),
        content: "You are a helpful assistant.".to_string(),
        enabled: true,
        order_no: 0,
    };
    let scheme = PromptSchemeReadResponseContract {
        id: "00000000-0000-0000-0000-000000000061".to_string(),
        created_at: "2026-01-01T00:00:00Z".to_string(),
        updated_at: "2026-01-01T00:00:00Z".to_string(),
        user_id: "00000000-0000-0000-0000-000000000001".to_string(),
        name: "Chat Scheme".to_string(),
        scope: "chat".to_string(),
        template_id: Some("00000000-0000-0000-0000-000000000020".to_string()),
        model_preset_id: Some("00000000-0000-0000-0000-000000000081".to_string()),
        temperature: 0.8,
        top_p: 0.9,
        max_tokens: 2048,
        reasoning_effort: Some("medium".to_string()),
        enable_thinking: true,
        is_default: false,
        bound_character_count: 1,
    };
    let custom_settings = SettingsModelReadResponseContract {
        id: Some("00000000-0000-0000-0000-000000000040".to_string()),
        task_type: "embedding".to_string(),
        assignment_mode: "custom".to_string(),
        provider: Some("openai".to_string()),
        model: Some("text-embedding-3-large".to_string()),
        config: Some(json!({
            "model_preset_id": "00000000-0000-0000-0000-000000000041"
        })),
        effective_preset_id: Some("00000000-0000-0000-0000-000000000041".to_string()),
        effective_preset_name: Some("Embedding Default".to_string()),
        admin_preset_id: Some("00000000-0000-0000-0000-000000000041".to_string()),
        admin_preset_name: Some("Embedding Default".to_string()),
        is_admin_default_configured: true,
        is_legacy_custom_config: false,
        created_at: Some("2026-01-01T00:00:00Z".to_string()),
        updated_at: Some("2026-01-01T00:00:00Z".to_string()),
        warning: None,
    };
    let follow_admin_settings = SettingsModelReadResponseContract {
        id: None,
        task_type: "table_fill".to_string(),
        assignment_mode: "follow_admin".to_string(),
        provider: Some("openai".to_string()),
        model: Some("gpt-4o-mini".to_string()),
        config: None,
        effective_preset_id: Some("00000000-0000-0000-0000-000000000041".to_string()),
        effective_preset_name: Some("Table Fill Default".to_string()),
        admin_preset_id: Some("00000000-0000-0000-0000-000000000041".to_string()),
        admin_preset_name: Some("Table Fill Default".to_string()),
        is_admin_default_configured: true,
        is_legacy_custom_config: false,
        created_at: None,
        updated_at: None,
        warning: None,
    };
    let detailed_settings = SettingsModelReadResponseContract {
        warning: Some(
            "1 character(s) have existing vectors with a locked embedding model. If the new model produces different dimensions, you may need to clear old vectors via DELETE /api/v1/memory/vectors/{character_id} before they can generate new embeddings.".to_string(),
        ),
        ..custom_settings.clone()
    };

    PromptReadContracts {
        template_list_response: vec![template.clone()],
        template_detail_response: PromptTemplateDetailResponseContract {
            template,
            blocks: vec![block],
        },
        scheme_list_response: vec![scheme.clone()],
        scheme_detail_response: scheme,
        settings_models_list_response: vec![custom_settings, follow_admin_settings],
        settings_model_detail_response: detailed_settings,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{PromptReadContracts, prompt_read_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn prompt_read_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("prompt_read_contracts.json"))
            .expect("fixture should exist");
        let contracts: PromptReadContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(prompt_read_contracts(), contracts);
    }

    #[test]
    fn prompt_read_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("prompt_read_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "prompt read contracts should stay object-shaped"
        );
    }
}
