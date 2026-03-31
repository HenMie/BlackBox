use serde::{Deserialize, Serialize};

use crate::model_preset_contracts::canonicalize_model_preset_type;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SettingsModelPresetValidationCase {
    pub name: String,
    pub task_type: String,
    pub preset_type: Option<String>,
    pub provider: String,
    pub model_name: String,
    pub expected: SettingsModelPresetValidationResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SettingsModelPresetValidationInvalidTaskContract {
    pub task_type: String,
    pub message_equals: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SettingsModelPresetValidationContracts {
    pub cases: Vec<SettingsModelPresetValidationCase>,
    pub invalid_task: SettingsModelPresetValidationInvalidTaskContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SettingsModelPresetValidationRequest {
    pub task_type: String,
    pub preset_type: Option<String>,
    pub provider: String,
    pub model_name: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SettingsModelPresetValidationResponseContract {
    pub task_type: String,
    pub required_preset_type: String,
    pub actual_preset_type: String,
    pub compatible: bool,
    pub error: Option<String>,
}

pub fn settings_model_preset_validation_contracts() -> SettingsModelPresetValidationContracts {
    SettingsModelPresetValidationContracts {
        cases: vec![
            SettingsModelPresetValidationCase {
                name: "embedding_accepts_embedding_alias".to_string(),
                task_type: "embedding".to_string(),
                preset_type: Some("embed".to_string()),
                provider: "openai".to_string(),
                model_name: "text-embedding-3-large".to_string(),
                expected: SettingsModelPresetValidationResponseContract {
                    task_type: "embedding".to_string(),
                    required_preset_type: "embedding".to_string(),
                    actual_preset_type: "embedding".to_string(),
                    compatible: true,
                    error: None,
                },
            },
            SettingsModelPresetValidationCase {
                name: "memory_rerank_requires_rerank".to_string(),
                task_type: "memory_rerank".to_string(),
                preset_type: Some("reranker".to_string()),
                provider: "openai".to_string(),
                model_name: "rerank-1".to_string(),
                expected: SettingsModelPresetValidationResponseContract {
                    task_type: "memory_rerank".to_string(),
                    required_preset_type: "rerank".to_string(),
                    actual_preset_type: "rerank".to_string(),
                    compatible: true,
                    error: None,
                },
            },
            SettingsModelPresetValidationCase {
                name: "image_generation_rejects_text_chat_preset".to_string(),
                task_type: "image_generation".to_string(),
                preset_type: Some("text".to_string()),
                provider: "openai".to_string(),
                model_name: "gpt-4o-mini".to_string(),
                expected: SettingsModelPresetValidationResponseContract {
                    task_type: "image_generation".to_string(),
                    required_preset_type: "image_generation".to_string(),
                    actual_preset_type: "text".to_string(),
                    compatible: false,
                    error: Some(
                        "Task image_generation requires a image_generation preset, got text"
                            .to_string(),
                    ),
                },
            },
            SettingsModelPresetValidationCase {
                name: "vision_accepts_text_models".to_string(),
                task_type: "vision".to_string(),
                preset_type: Some("text".to_string()),
                provider: "openai".to_string(),
                model_name: "gpt-4o-mini".to_string(),
                expected: SettingsModelPresetValidationResponseContract {
                    task_type: "vision".to_string(),
                    required_preset_type: "text".to_string(),
                    actual_preset_type: "text".to_string(),
                    compatible: true,
                    error: None,
                },
            },
        ],
        invalid_task: SettingsModelPresetValidationInvalidTaskContract {
            task_type: "bogus".to_string(),
            message_equals: "Unsupported task_type: bogus".to_string(),
        },
    }
}

pub fn expected_preset_type_for_task(task_type: &str) -> Result<&'static str, String> {
    match task_type {
        "main_chat" => Ok("text"),
        "embedding" => Ok("embedding"),
        "memory_query" => Ok("text"),
        "memory_rerank" => Ok("rerank"),
        "image_generation" => Ok("image_generation"),
        "vision" => Ok("text"),
        "table_fill" => Ok("text"),
        _ => Err(format!("Unsupported task_type: {task_type}")),
    }
}

pub fn materialize_settings_model_preset_validation(
    request: &SettingsModelPresetValidationRequest,
) -> Result<SettingsModelPresetValidationResponseContract, String> {
    let required_preset_type = expected_preset_type_for_task(&request.task_type)?;
    let actual_preset_type = canonicalize_model_preset_type(
        request.preset_type.as_deref(),
        &request.provider,
        &request.model_name,
    );
    let compatible = actual_preset_type == required_preset_type;
    let error = (!compatible).then(|| {
        format!(
            "Task {} requires a {} preset, got {}",
            request.task_type, required_preset_type, actual_preset_type
        )
    });

    Ok(SettingsModelPresetValidationResponseContract {
        task_type: request.task_type.clone(),
        required_preset_type: required_preset_type.to_string(),
        actual_preset_type,
        compatible,
        error,
    })
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use super::{
        SettingsModelPresetValidationContracts, SettingsModelPresetValidationRequest,
        materialize_settings_model_preset_validation, settings_model_preset_validation_contracts,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn settings_model_validation_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "settings_model_preset_validation_contracts.json",
        ))
        .expect("fixture should exist");
        let contracts: SettingsModelPresetValidationContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(settings_model_preset_validation_contracts(), contracts);
    }

    #[test]
    fn validation_materialization_reports_mismatch() {
        let response =
            materialize_settings_model_preset_validation(&SettingsModelPresetValidationRequest {
                task_type: "image_generation".to_string(),
                preset_type: Some("text".to_string()),
                provider: "openai".to_string(),
                model_name: "gpt-4o-mini".to_string(),
            })
            .expect("task type should be supported");

        assert!(!response.compatible);
        assert_eq!(
            response.error.as_deref(),
            Some("Task image_generation requires a image_generation preset, got text")
        );
    }
}
