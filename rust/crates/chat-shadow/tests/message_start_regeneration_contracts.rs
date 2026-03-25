use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_message_start_regeneration_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn message_start_regeneration_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    assert_eq!(fixture["subset"]["role"], Value::from("assistant"));
    assert_eq!(
        fixture["subset"]["regen_group_id"],
        Value::from("11111111-1111-4111-8111-111111111111")
    );
}

#[test]
fn message_start_regeneration_required_keys_match_truth_source() {
    let fixture = fixture_json();
    let required_keys: Vec<&str> = fixture["required_keys"]
        .as_array()
        .expect("required_keys should be an array")
        .iter()
        .map(|item| item.as_str().expect("required key should be string"))
        .collect();
    assert_eq!(
        required_keys,
        vec!["message_id", "conversation_id", "role", "regen_group_id"]
    );
}
