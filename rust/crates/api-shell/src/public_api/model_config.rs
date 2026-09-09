use chrono::{DateTime, Utc};
use serde_json::Value;
use sqlx::{PgPool, Row};
use uuid::Uuid;

use super::error::ApiError;

#[derive(Debug, Clone, PartialEq)]
pub struct ResolvedTaskGenerationConfig {
    pub model_preset_id: Uuid,
    pub temperature: Option<f64>,
    pub top_p: Option<f64>,
    pub max_tokens: u32,
    pub reasoning_effort: Option<String>,
    pub thinking_mode: String,
}

pub async fn resolve_task_generation_config(
    pool: &PgPool,
    user_id: Uuid,
    task_type: &str,
) -> Result<ResolvedTaskGenerationConfig, ApiError> {
    let row = sqlx::query(
        "SELECT ump.id AS profile_id, ump.model_preset_id AS user_preset_id, \
         ump.selection_invalidated_at, ump.temperature, ump.top_p, ump.max_tokens, \
         ump.reasoning_effort, ump.thinking_mode, mp.id AS selected_preset_id, \
         mp.max_output_tokens, mp.capabilities \
         FROM (SELECT 1) seed \
         LEFT JOIN user_model_profiles ump ON ump.user_id = $1 AND ump.task_type = $2 \
         LEFT JOIN model_presets user_mp ON user_mp.id = ump.model_preset_id \
           AND user_mp.user_id IS NULL AND user_mp.preset_type = 'text' \
           AND user_mp.is_enabled = TRUE AND user_mp.is_valid = TRUE \
           AND (user_mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs pc WHERE pc.id = user_mp.provider_config_id AND pc.is_enabled = TRUE AND pc.is_valid = TRUE)) \
           AND (user_mp.catalog_provider_id IS NULL OR EXISTS ( \
             SELECT 1 FROM model_catalog_models catalog \
             WHERE catalog.provider_id = user_mp.catalog_provider_id \
               AND catalog.model_id = user_mp.catalog_model_id AND catalog.available = TRUE)) \
         LEFT JOIN admin_model_task_defaults amd ON amd.task_type = $2 \
         LEFT JOIN model_presets admin_mp ON admin_mp.id = amd.model_preset_id \
           AND admin_mp.user_id IS NULL AND admin_mp.preset_type = 'text' \
           AND admin_mp.is_enabled = TRUE AND admin_mp.is_valid = TRUE \
           AND (admin_mp.provider_config_id IS NULL OR EXISTS (SELECT 1 FROM model_provider_configs pc WHERE pc.id = admin_mp.provider_config_id AND pc.is_enabled = TRUE AND pc.is_valid = TRUE)) \
           AND (admin_mp.catalog_provider_id IS NULL OR EXISTS ( \
             SELECT 1 FROM model_catalog_models catalog \
             WHERE catalog.provider_id = admin_mp.catalog_provider_id \
               AND catalog.model_id = admin_mp.catalog_model_id AND catalog.available = TRUE)) \
         LEFT JOIN model_presets mp ON mp.id = CASE \
           WHEN ump.selection_invalidated_at IS NOT NULL THEN NULL \
           WHEN user_mp.id IS NOT NULL THEN user_mp.id \
           WHEN ump.id IS NOT NULL AND ump.model_preset_id IS NOT NULL THEN NULL \
           ELSE admin_mp.id END",
    )
    .bind(user_id)
    .bind(task_type)
    .fetch_one(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to resolve task model configuration"))?;

    let invalidated_at: Option<DateTime<Utc>> = row.get("selection_invalidated_at");
    if invalidated_at.is_some() {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model was removed; choose another model"
        )));
    }
    let user_preset_id: Option<Uuid> = row.get("user_preset_id");
    let selected_preset_id: Option<Uuid> = row.get("selected_preset_id");
    if user_preset_id.is_some() && selected_preset_id.is_none() {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model is unavailable or not validated"
        )));
    }
    let model_preset_id = selected_preset_id.ok_or_else(|| {
        ApiError::conflict(format!(
            "No {task_type} model is configured; select a model in settings"
        ))
    })?;
    let max_output_tokens: i32 = row.get("max_output_tokens");
    let max_tokens = row
        .get::<Option<i32>, _>("max_tokens")
        .unwrap_or(max_output_tokens.min(65_535));
    if max_tokens <= 0 || max_tokens > max_output_tokens {
        return Err(ApiError::conflict(format!(
            "The configured {task_type} max_tokens is incompatible with the selected model"
        )));
    }
    let capabilities: Value = row.get("capabilities");
    let capability = |key: &str| {
        capabilities
            .get(key)
            .and_then(Value::as_bool)
            .unwrap_or(false)
    };
    let temperature: Option<f64> = row.get("temperature");
    let top_p: Option<f64> = row.get("top_p");
    let reasoning_effort: Option<String> = row.get("reasoning_effort");
    let thinking_mode = row
        .get::<Option<String>, _>("thinking_mode")
        .unwrap_or_else(|| "auto".to_string());
    if temperature.is_some() && !capability("temperature") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support temperature overrides"
        )));
    }
    if top_p.is_some() && !capability("top_p") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support top_p overrides"
        )));
    }
    if let Some(effort) = reasoning_effort.as_deref() {
        if !capability("reasoning") {
            return Err(ApiError::conflict(format!(
                "The selected {task_type} model does not support reasoning effort"
            )));
        }
        if capabilities
            .get("reasoning_efforts")
            .and_then(Value::as_array)
            .is_some_and(|values| {
                !values.is_empty() && !values.iter().any(|value| value.as_str() == Some(effort))
            })
        {
            return Err(ApiError::conflict(format!(
                "The configured {task_type} reasoning effort is incompatible with the selected model"
            )));
        }
    }
    if thinking_mode != "auto" && !capability("thinking") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support thinking mode overrides"
        )));
    }

    Ok(ResolvedTaskGenerationConfig {
        model_preset_id,
        temperature,
        top_p,
        max_tokens: max_tokens as u32,
        reasoning_effort,
        thinking_mode,
    })
}
