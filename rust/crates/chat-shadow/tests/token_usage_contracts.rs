use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_token_usage_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn token_usage_exact_provider_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    let subset = &fixture["token_usage_exact_provider"]["subset"];
    let expected = [
        ("provider", Value::from("fake")),
        ("model", Value::from("fake-model")),
        ("prompt_tokens", Value::from(12)),
        ("cache_write_prompt_tokens", Value::from(0)),
        ("cache_read_prompt_tokens", Value::from(0)),
        ("completion_tokens", Value::from(6)),
        ("total_tokens", Value::from(18)),
        ("estimated_cost", Value::from(0.0)),
    ];
    for (key, value) in expected {
        assert_eq!(
            subset[key], value,
            "unexpected exact-provider value for {key}"
        );
    }
}

#[test]
fn token_usage_estimated_fallback_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    let subset = &fixture["token_usage_estimated_fallback"]["subset"];
    let expected = [
        ("provider", Value::from("fake")),
        ("model", Value::from("fake-model")),
        ("prompt_tokens", Value::from(0)),
        ("cache_write_prompt_tokens", Value::from(0)),
        ("cache_read_prompt_tokens", Value::from(0)),
        ("completion_tokens", Value::from(3)),
        ("total_tokens", Value::from(3)),
        ("estimated_cost", Value::from(0.0)),
    ];
    for (key, value) in expected {
        assert_eq!(
            subset[key], value,
            "unexpected estimated-fallback value for {key}"
        );
    }
}
