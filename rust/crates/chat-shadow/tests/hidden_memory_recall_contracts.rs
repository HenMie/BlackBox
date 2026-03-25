use serde_json::Value;
use std::{fs, path::PathBuf};

fn hidden_fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_hidden_memory_recall_contracts.json")
}

fn hidden_fixture() -> Value {
    let raw = fs::read_to_string(hidden_fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn hidden_memory_recall_transcript_matches_shared_truth_source() {
    let fixture = hidden_fixture();
    let expected: Vec<&str> = fixture["hidden_memory_recall_reply"]
        .as_array()
        .expect("hidden_memory_recall_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(
        expected,
        vec![
            "message_start",
            "prompt_inspect",
            "content_chunk",
            "token_usage",
            "done"
        ]
    );
}

#[test]
fn hidden_memory_recall_forbidden_events_match_shared_truth_source() {
    let fixture = hidden_fixture();
    let forbidden: Vec<&str> = fixture["forbidden_events"]
        .as_array()
        .expect("forbidden_events should be an array")
        .iter()
        .map(|item| item.as_str().expect("forbidden event should be string"))
        .collect();
    assert_eq!(forbidden, vec!["memory_recall_progress", "memory_trigger"]);
}

#[test]
fn hidden_memory_recall_section_keys_match_shared_truth_source() {
    let fixture = hidden_fixture();
    let section_keys: Vec<&str> = fixture["prompt_inspect_memory_sections"]["section_keys_all_of"]
        .as_array()
        .expect("section_keys_all_of should be an array")
        .iter()
        .map(|item| item.as_str().expect("section key should be string"))
        .collect();
    assert_eq!(
        section_keys,
        vec![
            "memory_structured_hits",
            "memory_chat_hits",
            "template_messages"
        ]
    );
}
