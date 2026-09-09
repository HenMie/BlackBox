use serde_json::{Map, Value, json};

use crate::model_catalog::ModelCatalogError;

pub const SCHEMA_VERSION: &str = "blackbox.model-catalog.v1";

fn invalid(path: &str, message: &str) -> ModelCatalogError {
    ModelCatalogError::InvalidPayload(format!("{path}: {message}"))
}

pub fn limit(value: Option<&Value>, path: &str) -> Result<Option<i32>, ModelCatalogError> {
    value
        .map(|value| {
            value
                .as_u64()
                .and_then(|n| i32::try_from(n).ok())
                .ok_or_else(|| invalid(path, "must be a non-negative PostgreSQL integer"))
        })
        .transpose()
}

fn validate_cost(cost: &Value, path: &str) -> Result<(), ModelCatalogError> {
    let object = cost
        .as_object()
        .ok_or_else(|| invalid(path, "must be an object"))?;
    for key in [
        "input",
        "output",
        "reasoning",
        "cache_read",
        "cache_write",
        "input_audio",
        "output_audio",
    ] {
        if let Some(value) = object.get(key)
            && !value.as_f64().is_some_and(|n| n.is_finite() && n >= 0.0)
        {
            return Err(invalid(
                &format!("{path}.{key}"),
                "must be a non-negative finite price in USD / million tokens",
            ));
        }
    }
    if let Some(tiers) = object.get("tiers") {
        let tiers = tiers
            .as_array()
            .ok_or_else(|| invalid(&format!("{path}.tiers"), "must be an array"))?;
        let mut sizes = std::collections::HashSet::new();
        for (index, tier) in tiers.iter().enumerate() {
            let tier_path = format!("{path}.tiers[{index}]");
            validate_cost(tier, &tier_path)?;
            let size = limit(
                tier.pointer("/tier/size"),
                &format!("{tier_path}.tier.size"),
            )?
            .ok_or_else(|| invalid(&format!("{tier_path}.tier.size"), "is required"))?;
            if !sizes.insert(size) {
                return Err(invalid(
                    &format!("{tier_path}.tier.size"),
                    "duplicates another context tier",
                ));
            }
        }
    }
    if let Some(cost) = object.get("context_over_200k") {
        validate_cost(cost, &format!("{path}.context_over_200k"))?;
    }
    Ok(())
}

pub fn normalize(
    model: &Map<String, Value>,
    capabilities: &Value,
    source_hash: &str,
    identity: &str,
) -> Result<Value, ModelCatalogError> {
    let path = format!("providers.{identity}");
    for key in [
        "temperature",
        "top_p",
        "reasoning",
        "attachment",
        "tool_call",
        "structured_output",
    ] {
        if let Some(value) = model.get(key)
            && !value.is_boolean()
        {
            return Err(invalid(&format!("{path}.{key}"), "must be a boolean"));
        }
    }
    if let Some(limits) = model.get("limit") {
        let limits = limits
            .as_object()
            .ok_or_else(|| invalid(&format!("{path}.limit"), "must be an object"))?;
        for key in ["context", "input", "output"] {
            limit(limits.get(key), &format!("{path}.limit.{key}"))?;
        }
    }
    if let Some(modalities) = model.get("modalities") {
        let modalities = modalities
            .as_object()
            .ok_or_else(|| invalid(&format!("{path}.modalities"), "must be an object"))?;
        for key in ["input", "output"] {
            if !modalities
                .get(key)
                .and_then(Value::as_array)
                .is_some_and(|items| items.iter().all(Value::is_string))
            {
                return Err(invalid(
                    &format!("{path}.modalities.{key}"),
                    "must be an array of modality names",
                ));
            }
        }
    }
    if let Some(cost) = model.get("cost") {
        validate_cost(cost, &format!("{path}.cost"))?;
    }
    if let Some(options) = model.get("reasoning_options") {
        let options = options
            .as_array()
            .ok_or_else(|| invalid(&format!("{path}.reasoning_options"), "must be an array"))?;
        for (index, option) in options.iter().enumerate() {
            let option_path = format!("{path}.reasoning_options[{index}]");
            match option.get("type").and_then(Value::as_str) {
                Some("effort") => {
                    if !option
                        .get("values")
                        .and_then(Value::as_array)
                        .is_some_and(|values| {
                            values
                                .iter()
                                .all(|v| v.is_null() || v.as_str().is_some_and(|s| !s.is_empty()))
                        })
                    {
                        return Err(invalid(
                            &format!("{option_path}.values"),
                            "must be an array of effort names or null",
                        ));
                    }
                }
                Some("budget_tokens") => {
                    for (key, minimum) in [("min", -1), ("max", 0)] {
                        if let Some(value) = option.get(key)
                            && value.as_i64().is_none_or(|v| v < minimum)
                        {
                            return Err(invalid(
                                &format!("{option_path}.{key}"),
                                "invalid reasoning budget bound",
                            ));
                        }
                    }
                    if let (Some(min), Some(max)) = (
                        option.get("min").and_then(Value::as_i64),
                        option.get("max").and_then(Value::as_i64),
                    ) && min > max
                    {
                        return Err(invalid(
                            &format!("{option_path}.min"),
                            "must not exceed max",
                        ));
                    }
                }
                Some(_) => {} // Future option types remain metadata, never request parameters.
                None => return Err(invalid(&format!("{option_path}.type"), "must be a string")),
            }
        }
    }
    if let Some(value) = model.get("interleaved")
        && value != &Value::Bool(true)
        && value
            .get("field")
            .and_then(Value::as_str)
            .is_none_or(|field| field.is_empty())
    {
        return Err(invalid(
            &format!("{path}.interleaved"),
            "must be true or an object with a field name",
        ));
    }
    Ok(json!({
        "schema_version": SCHEMA_VERSION,
        "source_hash": source_hash,
        "price_unit": {"currency": "USD", "tokens": 1_000_000},
        "capabilities": capabilities,
        "modalities": model.get("modalities"),
        "limit": model.get("limit"),
        "cost": model.get("cost"),
        "reasoning_options": model.get("reasoning_options"),
        "interleaved": model.get("interleaved"),
    }))
}
