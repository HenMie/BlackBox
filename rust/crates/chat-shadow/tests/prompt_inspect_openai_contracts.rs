use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_prompt_inspect_openai_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn prompt_inspect_openai_subset_matches_focused_truth() {
    let fixture = fixture_json();
    let model_info = &fixture["subset"]["model_info"];

    assert_eq!(
        model_info["base_url"],
        Value::from("https://api.openai.com/v1")
    );
    assert_eq!(
        model_info["token_estimate_mode"],
        Value::from("exact_local")
    );
}

#[test]
fn prompt_inspect_openai_section_and_message_constraints_match_focused_truth() {
    let fixture = fixture_json();

    let section_keys_all_of: Vec<&str> = fixture["section_keys_all_of"]
        .as_array()
        .expect("section_keys_all_of should be an array")
        .iter()
        .map(|item| item.as_str().expect("section key should be string"))
        .collect();
    assert_eq!(section_keys_all_of, vec!["template_messages"]);

    let section_keys_none_of: Vec<&str> = fixture["section_keys_none_of"]
        .as_array()
        .expect("section_keys_none_of should be an array")
        .iter()
        .map(|item| item.as_str().expect("section key should be string"))
        .collect();
    assert_eq!(section_keys_none_of, vec!["chat_history"]);

    let message_expectations = fixture["message_index_expectations"]
        .as_array()
        .expect("message_index_expectations should be an array");
    assert_eq!(message_expectations.len(), 1);
    assert_eq!(message_expectations[0]["index"], Value::from(1));
    assert_eq!(
        message_expectations[0]["subset"]["content"],
        Value::from("current question")
    );
}
