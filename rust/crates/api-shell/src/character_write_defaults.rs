use serde_json::{Map, Value, json};

pub fn build_character_create_write_defaults_payload(raw: &Map<String, Value>) -> Value {
    json!({
        "diary_auto_rule": defaulted_rule(raw, "diary_auto_rule", default_diary_auto_rule()),
        "moment_auto_rule": defaulted_rule(raw, "moment_auto_rule", default_moment_auto_rule()),
    })
}

pub fn build_character_update_write_defaults_payload(raw: &Map<String, Value>) -> Value {
    let mut payload = Map::new();
    patch_explicit_rule_default(
        raw,
        &mut payload,
        "diary_auto_rule",
        default_diary_auto_rule(),
    );
    patch_explicit_rule_default(
        raw,
        &mut payload,
        "moment_auto_rule",
        default_moment_auto_rule(),
    );
    Value::Object(payload)
}

fn patch_explicit_rule_default(
    raw: &Map<String, Value>,
    payload: &mut Map<String, Value>,
    key: &'static str,
    default: Value,
) {
    if let Some(value) = raw.get(key) {
        payload.insert(key.to_string(), defaulted_value(value, default));
    }
}

fn defaulted_rule(raw: &Map<String, Value>, key: &'static str, default: Value) -> Value {
    raw.get(key)
        .map(|value| defaulted_value(value, default.clone()))
        .unwrap_or(default)
}

fn defaulted_value(value: &Value, default: Value) -> Value {
    if value.is_null() {
        default
    } else {
        value.clone()
    }
}

fn default_diary_auto_rule() -> Value {
    json!({ "time": "23:00" })
}

fn default_moment_auto_rule() -> Value {
    json!({
        "mode": "fixed_time",
        "daily_max_posts": 1,
        "fixed_time": { "time": "20:00" },
        "probability": {
            "interval_minutes": 60,
            "probability": 0.3
        },
        "random_window": {
            "start_time": "09:00",
            "end_time": "22:00",
            "posts_per_day": 1
        }
    })
}

#[cfg(test)]
mod tests {
    use serde_json::{Map, json};

    use super::{
        build_character_create_write_defaults_payload,
        build_character_update_write_defaults_payload,
    };

    #[test]
    fn create_defaults_fill_missing_rules() {
        let payload = build_character_create_write_defaults_payload(&Map::new());
        assert_eq!(payload["diary_auto_rule"]["time"], "23:00");
        assert_eq!(payload["moment_auto_rule"]["mode"], "fixed_time");
    }

    #[test]
    fn update_defaults_only_replace_explicit_nulls() {
        let raw = Map::from_iter([("diary_auto_rule".to_string(), json!(null))]);
        let payload = build_character_update_write_defaults_payload(&raw);
        assert_eq!(payload["diary_auto_rule"]["time"], "23:00");
        assert!(payload.get("moment_auto_rule").is_none());
    }
}
