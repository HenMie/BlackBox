use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_prompt_inspect_openai_compat_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn prompt_inspect_openai_compat_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    let subset = &fixture["subset"];
    let model_info = &subset["model_info"];
    let expected_model_info = [
        ("provider", Value::from("openai")),
        ("model", Value::from("gpt-4o")),
        ("base_url", Value::from("https://compat.example/v1")),
        ("token_estimate_mode", Value::from("exact_local")),
        (
            "token_estimate_source",
            Value::from("tiktoken_openai_compat"),
        ),
        (
            "token_estimate_reason",
            Value::from("encoding:o200k_base_openai_compat"),
        ),
    ];

    for (key, value) in expected_model_info {
        assert_eq!(
            model_info[key], value,
            "unexpected model_info value for {key}"
        );
    }
    assert_eq!(subset["total_token_estimate"], Value::from(19));
}

#[test]
fn prompt_inspect_openai_compat_sections_and_messages_match_truth_source() {
    let fixture = fixture_json();

    let expected_sections = [
        ("system_prompt", 7, 1, None),
        ("template_messages", 53, 26, Some(2)),
    ];
    let sections = fixture["section_expectations"]
        .as_array()
        .expect("section_expectations should be array");
    assert_eq!(sections.len(), expected_sections.len());
    for (section, (key, char_count, token_estimate, message_count)) in
        sections.iter().zip(expected_sections)
    {
        assert_eq!(section["key"], Value::from(key));
        assert_eq!(section["subset"]["char_count"], Value::from(char_count));
        assert_eq!(
            section["subset"]["token_estimate"],
            Value::from(token_estimate)
        );
        match message_count {
            Some(count) => assert_eq!(section["subset"]["message_count"], Value::from(count)),
            None => assert!(section["subset"]["message_count"].is_null()),
        }
    }

    let expected_messages = [(0, "system", 1), (1, "user", 18)];
    let messages = fixture["message_index_expectations"]
        .as_array()
        .expect("message_index_expectations should be array");
    assert_eq!(messages.len(), expected_messages.len());
    for (message, (index, role, token_estimate)) in messages.iter().zip(expected_messages) {
        assert_eq!(message["index"], Value::from(index));
        assert_eq!(message["subset"]["role"], Value::from(role));
        assert_eq!(
            message["subset"]["token_estimate"],
            Value::from(token_estimate)
        );
    }
}
