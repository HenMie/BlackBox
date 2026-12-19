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
    pub top_k: Option<u32>,
    pub presence_penalty: Option<f64>,
    pub frequency_penalty: Option<f64>,
    pub seed: Option<u64>,
    pub max_tokens: u32,
    pub reasoning_effort: Option<String>,
    pub reasoning_budget: Option<u32>,
    pub reasoning_enabled: Option<bool>,
    pub response_format: Option<Value>,
    pub parallel_tool_calls: Option<bool>,
    pub thinking_mode: String,
}

pub(crate) const RESOLVE_TASK_GENERATION_CONFIG_SQL: &str = "SELECT ump.id AS profile_id, ump.model_preset_id AS user_preset_id, \
         ump.selection_invalidated_at, ump.temperature, ump.top_p, ump.top_k, \
         ump.presence_penalty, ump.frequency_penalty, ump.seed, ump.max_tokens, \
         ump.reasoning_effort, ump.reasoning_budget, ump.reasoning_enabled, \
         ump.response_format, ump.parallel_tool_calls, ump.thinking_mode, \
         mp.id AS selected_preset_id, mp.max_output_tokens, mp.capabilities \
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
           ELSE admin_mp.id END";

#[derive(Debug, Clone)]
pub(crate) struct RawTaskGenerationConfigRow {
    pub selection_invalidated_at: Option<DateTime<Utc>>,
    pub user_preset_id: Option<Uuid>,
    pub selected_preset_id: Option<Uuid>,
    pub max_output_tokens: Option<i32>,
    pub capabilities: Option<Value>,
    pub temperature: Option<f64>,
    pub top_p: Option<f64>,
    pub top_k: Option<i32>,
    pub presence_penalty: Option<f64>,
    pub frequency_penalty: Option<f64>,
    pub seed: Option<i64>,
    pub max_tokens: Option<i32>,
    pub reasoning_effort: Option<String>,
    pub reasoning_budget: Option<i32>,
    pub reasoning_enabled: Option<bool>,
    pub response_format: Option<Value>,
    pub parallel_tool_calls: Option<bool>,
    pub thinking_mode: Option<String>,
}

pub(crate) fn resolve_task_generation_config_from_raw(
    task_type: &str,
    row: RawTaskGenerationConfigRow,
) -> Result<ResolvedTaskGenerationConfig, ApiError> {
    if row.selection_invalidated_at.is_some() {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model was removed; choose another model"
        )));
    }
    if row.user_preset_id.is_some() && row.selected_preset_id.is_none() {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model is unavailable or not validated"
        )));
    }
    let model_preset_id = row.selected_preset_id.ok_or_else(|| {
        ApiError::conflict(format!(
            "No {task_type} model is configured; select a model in settings"
        ))
    })?;
    let max_output_tokens = row.max_output_tokens.ok_or_else(|| {
        ApiError::conflict(format!(
            "No {task_type} model is configured; select a model in settings"
        ))
    })?;
    let max_tokens = row.max_tokens.unwrap_or(max_output_tokens.min(65_535));
    if max_tokens <= 0 || max_tokens > max_output_tokens {
        return Err(ApiError::conflict(format!(
            "The configured {task_type} max_tokens is incompatible with the selected model"
        )));
    }
    let capabilities = row.capabilities.unwrap_or_else(|| serde_json::json!({}));
    let capability = |key: &str| {
        capabilities
            .get(key)
            .and_then(Value::as_bool)
            .unwrap_or(false)
    };
    let temperature = row.temperature;
    let top_p = row.top_p;
    let top_k = match row.top_k {
        Some(value) if value <= 0 => {
            return Err(ApiError::conflict(format!(
                "The configured {task_type} top_k must be positive"
            )));
        }
        Some(value) => Some(value as u32),
        None => None,
    };
    let presence_penalty = row.presence_penalty;
    if presence_penalty.is_some_and(|value| !(-2.0..=2.0).contains(&value)) {
        return Err(ApiError::conflict(format!(
            "The configured {task_type} presence_penalty must be between -2 and 2"
        )));
    }
    let frequency_penalty = row.frequency_penalty;
    if frequency_penalty.is_some_and(|value| !(-2.0..=2.0).contains(&value)) {
        return Err(ApiError::conflict(format!(
            "The configured {task_type} frequency_penalty must be between -2 and 2"
        )));
    }
    let seed = match row.seed {
        Some(value) if value < 0 => {
            return Err(ApiError::conflict(format!(
                "The configured {task_type} seed must be non-negative"
            )));
        }
        Some(value) => Some(value as u64),
        None => None,
    };
    let reasoning_effort = row.reasoning_effort;
    let reasoning_budget = match row.reasoning_budget {
        Some(value) if value < 0 => {
            return Err(ApiError::conflict(format!(
                "The configured {task_type} reasoning_budget must be non-negative"
            )));
        }
        Some(value) => Some(value as u32),
        None => None,
    };
    let reasoning_enabled = row.reasoning_enabled;
    let response_format = row.response_format;
    let parallel_tool_calls = row.parallel_tool_calls;
    let thinking_mode = row.thinking_mode.unwrap_or_else(|| "auto".to_string());
    if !matches!(thinking_mode.as_str(), "auto" | "enabled" | "disabled") {
        return Err(ApiError::conflict(format!(
            "The configured {task_type} thinking_mode is invalid"
        )));
    }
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
    if top_k.is_some() && !capability("top_k") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support top_k overrides"
        )));
    }
    if reasoning_budget.is_some() && !capability("reasoning") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support reasoning budget overrides"
        )));
    }
    if reasoning_enabled.is_some() && !capability("reasoning") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support reasoning toggles"
        )));
    }
    if matches!(
        (reasoning_enabled, thinking_mode.as_str()),
        (Some(true), "disabled") | (Some(false), "enabled")
    ) {
        return Err(ApiError::conflict(format!(
            "The configured {task_type} reasoning_enabled conflicts with thinking_mode"
        )));
    }
    if (thinking_mode == "disabled" || reasoning_enabled == Some(false))
        && reasoning_budget.is_some_and(|budget| budget > 0)
    {
        return Err(ApiError::conflict(format!(
            "The configured {task_type} reasoning_budget conflicts with disabled thinking"
        )));
    }
    if response_format.is_some() && !capability("structured_output") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support structured response formats"
        )));
    }
    if parallel_tool_calls.is_some() && !capability("tool_call") {
        return Err(ApiError::conflict(format!(
            "The selected {task_type} model does not support tool calls"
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
        top_k,
        presence_penalty,
        frequency_penalty,
        seed,
        max_tokens: max_tokens as u32,
        reasoning_effort,
        reasoning_budget,
        reasoning_enabled,
        response_format,
        parallel_tool_calls,
        thinking_mode,
    })
}

pub async fn resolve_task_generation_config(
    pool: &PgPool,
    user_id: Uuid,
    task_type: &str,
) -> Result<ResolvedTaskGenerationConfig, ApiError> {
    let row = sqlx::query(RESOLVE_TASK_GENERATION_CONFIG_SQL)
        .bind(user_id)
        .bind(task_type)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to resolve task model configuration"))?;

    resolve_task_generation_config_from_raw(
        task_type,
        RawTaskGenerationConfigRow {
            selection_invalidated_at: row.try_get("selection_invalidated_at")?,
            user_preset_id: row.try_get("user_preset_id")?,
            selected_preset_id: row.try_get("selected_preset_id")?,
            max_output_tokens: row.try_get("max_output_tokens")?,
            capabilities: row.try_get("capabilities")?,
            temperature: row.try_get("temperature")?,
            top_p: row.try_get("top_p")?,
            top_k: row.try_get("top_k")?,
            presence_penalty: row.try_get("presence_penalty")?,
            frequency_penalty: row.try_get("frequency_penalty")?,
            seed: row.try_get("seed")?,
            max_tokens: row.try_get("max_tokens")?,
            reasoning_effort: row.try_get("reasoning_effort")?,
            reasoning_budget: row.try_get("reasoning_budget")?,
            reasoning_enabled: row.try_get("reasoning_enabled")?,
            response_format: row.try_get("response_format")?,
            parallel_tool_calls: row.try_get("parallel_tool_calls")?,
            thinking_mode: row.try_get("thinking_mode")?,
        },
    )
}

#[cfg(test)]
mod tests {
    use axum::http::StatusCode;
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        RESOLVE_TASK_GENERATION_CONFIG_SQL, RawTaskGenerationConfigRow,
        resolve_task_generation_config_from_raw,
    };

    fn full_capabilities() -> serde_json::Value {
        json!({
            "temperature": true,
            "top_p": true,
            "top_k": true,
            "reasoning": true,
            "reasoning_efforts": ["low", "medium", "high"],
            "thinking": true,
            "structured_output": true,
            "tool_call": true,
        })
    }

    fn base_row(preset_id: Uuid) -> RawTaskGenerationConfigRow {
        RawTaskGenerationConfigRow {
            selection_invalidated_at: None,
            user_preset_id: Some(preset_id),
            selected_preset_id: Some(preset_id),
            max_output_tokens: Some(8_192),
            capabilities: Some(full_capabilities()),
            temperature: Some(0.7),
            top_p: Some(0.9),
            top_k: Some(40),
            presence_penalty: Some(0.25),
            frequency_penalty: Some(-0.5),
            seed: Some(42),
            max_tokens: Some(2_048),
            reasoning_effort: Some("medium".to_string()),
            reasoning_budget: Some(1_024),
            reasoning_enabled: Some(true),
            response_format: Some(json!({"type": "json_object"})),
            parallel_tool_calls: Some(false),
            thinking_mode: Some("auto".to_string()),
        }
    }

    #[test]
    fn resolve_query_selects_all_extended_sampling_and_reasoning_columns() {
        for column in [
            "ump.top_k",
            "ump.presence_penalty",
            "ump.frequency_penalty",
            "ump.seed",
            "ump.reasoning_budget",
            "ump.reasoning_enabled",
            "ump.response_format",
            "ump.parallel_tool_calls",
        ] {
            assert!(
                RESOLVE_TASK_GENERATION_CONFIG_SQL.contains(column),
                "resolve_task_generation_config SQL must select {column}"
            );
        }
    }

    #[test]
    fn resolve_preserves_all_eight_extended_parameters_when_supported() {
        let preset_id = Uuid::new_v4();
        let resolved = resolve_task_generation_config_from_raw("diary", base_row(preset_id))
            .expect("supported extended parameters should resolve cleanly");

        assert_eq!(resolved.model_preset_id, preset_id);
        assert_eq!(resolved.temperature, Some(0.7));
        assert_eq!(resolved.top_p, Some(0.9));
        assert_eq!(resolved.top_k, Some(40));
        assert_eq!(resolved.presence_penalty, Some(0.25));
        assert_eq!(resolved.frequency_penalty, Some(-0.5));
        assert_eq!(resolved.seed, Some(42));
        assert_eq!(resolved.max_tokens, 2_048);
        assert_eq!(resolved.reasoning_effort.as_deref(), Some("medium"));
        assert_eq!(resolved.reasoning_budget, Some(1_024));
        assert_eq!(resolved.reasoning_enabled, Some(true));
        assert_eq!(
            resolved.response_format,
            Some(json!({"type": "json_object"}))
        );
        assert_eq!(resolved.parallel_tool_calls, Some(false));
        assert_eq!(resolved.thinking_mode, "auto");
    }

    #[test]
    fn resolve_rejects_unsupported_extended_capabilities_and_invalid_ranges() {
        let preset_id = Uuid::new_v4();

        let mut no_top_k = base_row(preset_id);
        no_top_k.capabilities = Some(json!({
            "temperature": true,
            "top_p": true,
            "reasoning": true,
            "structured_output": true,
            "tool_call": true,
        }));
        let err = resolve_task_generation_config_from_raw("moment", no_top_k)
            .expect_err("top_k should fail when capability is absent");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert!(err.detail.contains("top_k"));

        let mut no_structured = base_row(preset_id);
        no_structured.capabilities = Some(json!({
            "temperature": true,
            "top_p": true,
            "top_k": true,
            "reasoning": true,
            "tool_call": true,
        }));
        let err = resolve_task_generation_config_from_raw("diary", no_structured)
            .expect_err("response_format should fail without structured_output capability");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert!(err.detail.contains("structured response formats"));

        let mut no_tools = base_row(preset_id);
        no_tools.capabilities = Some(json!({
            "temperature": true,
            "top_p": true,
            "top_k": true,
            "reasoning": true,
            "structured_output": true,
        }));
        let err = resolve_task_generation_config_from_raw("diary", no_tools)
            .expect_err("parallel_tool_calls should fail without tool_call capability");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert!(err.detail.contains("tool calls"));

        let mut bad_penalty = base_row(preset_id);
        bad_penalty.presence_penalty = Some(2.5);
        let err = resolve_task_generation_config_from_raw("diary", bad_penalty)
            .expect_err("out-of-range presence_penalty should fail");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert!(err.detail.contains("presence_penalty"));

        let mut conflicting_thinking = base_row(preset_id);
        conflicting_thinking.reasoning_enabled = Some(true);
        conflicting_thinking.thinking_mode = Some("disabled".to_string());
        let err = resolve_task_generation_config_from_raw("diary", conflicting_thinking)
            .expect_err("reasoning_enabled=true with thinking_mode=disabled should conflict");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert!(err.detail.contains("reasoning_enabled"));

        let mut disabled_with_budget = base_row(preset_id);
        disabled_with_budget.reasoning_enabled = Some(false);
        disabled_with_budget.reasoning_budget = Some(1_024);
        disabled_with_budget.thinking_mode = Some("auto".to_string());
        let err = resolve_task_generation_config_from_raw("diary", disabled_with_budget)
            .expect_err("reasoning_enabled=false with positive reasoning_budget should conflict");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert!(err.detail.contains("reasoning_budget"));

        let mut mode_disabled_with_budget = base_row(preset_id);
        mode_disabled_with_budget.reasoning_enabled = None;
        mode_disabled_with_budget.reasoning_budget = Some(1_024);
        mode_disabled_with_budget.thinking_mode = Some("disabled".to_string());
        let err = resolve_task_generation_config_from_raw("diary", mode_disabled_with_budget)
            .expect_err("thinking_mode=disabled with positive reasoning_budget should conflict");
        assert_eq!(err.status, StatusCode::CONFLICT);
        assert!(err.detail.contains("reasoning_budget"));
    }
}
