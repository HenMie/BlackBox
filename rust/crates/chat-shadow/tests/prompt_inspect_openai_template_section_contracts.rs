use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_prompt_inspect_openai_template_section_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn prompt_inspect_openai_template_section_matches_shared_truth_source() {
    let fixture = fixture_json();
    let sections = fixture["section_expectations"]
        .as_array()
        .expect("section_expectations should be array");
    assert_eq!(sections.len(), 1);
    assert_eq!(sections[0]["key"], Value::from("template_messages"));
    assert_eq!(sections[0]["subset"]["message_count"], Value::from(2));
}
