use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_prompt_inspect_memory_sections_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn prompt_inspect_memory_section_keys_have_expected_shape() {
    let fixture = fixture_json();
    let section_keys: Vec<&str> = fixture["section_keys_all_of"]
        .as_array()
        .expect("section_keys_all_of should be an array")
        .iter()
        .map(|item| item.as_str().expect("section key should be string"))
        .collect();

    assert_eq!(section_keys.len(), 3);

    let unique_keys: std::collections::HashSet<&str> = section_keys.iter().copied().collect();
    assert_eq!(unique_keys.len(), section_keys.len());
}

#[test]
fn prompt_inspect_memory_section_subsets_are_self_consistent() {
    let fixture = fixture_json();
    let sections = fixture["section_expectations"]
        .as_array()
        .expect("section_expectations should be an array");

    let section_keys = fixture["section_keys_all_of"]
        .as_array()
        .expect("section_keys_all_of should be an array");

    assert_eq!(sections.len(), 2);
    assert_eq!(section_keys.len(), sections.len() + 1);

    for section in sections {
        let key = section["key"]
            .as_str()
            .expect("section key should be string");
        assert!(
            section_keys.iter().any(|item| item.as_str() == Some(key)),
            "section key {key} should appear in section_keys_all_of"
        );

        let content = section["subset"]["content"]
            .as_str()
            .expect("section content should be string");
        let char_count = section["subset"]["char_count"]
            .as_u64()
            .expect("char_count should be u64");
        let token_estimate = section["subset"]["token_estimate"]
            .as_u64()
            .expect("token_estimate should be u64");

        assert_eq!(char_count as usize, content.chars().count());
        assert_eq!(
            section["subset"]["char_count"],
            Value::from(content.chars().count() as u64)
        );
        assert!(token_estimate > 0, "token_estimate should be positive");
    }
}
