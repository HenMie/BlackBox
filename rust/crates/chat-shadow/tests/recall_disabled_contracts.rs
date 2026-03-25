use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_recall_disabled_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn recall_disabled_transcript_matches_shared_truth_source() {
    let fixture = fixture_json();
    let transcript: Vec<&str> = fixture["recall_disabled_reply"]
        .as_array()
        .expect("recall_disabled_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(
        transcript,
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
fn recall_disabled_forbidden_events_match_shared_truth_source() {
    let fixture = fixture_json();
    let forbidden_events: Vec<&str> = fixture["forbidden_events"]
        .as_array()
        .expect("forbidden_events should be an array")
        .iter()
        .map(|item| item.as_str().expect("forbidden event should be string"))
        .collect();
    assert_eq!(
        forbidden_events,
        vec!["memory_recall_progress", "memory_trigger"]
    );
}

#[test]
fn recall_disabled_prompt_inspect_section_keys_match_shared_truth_source() {
    let fixture = fixture_json();
    let all_of: Vec<&str> = fixture["prompt_inspect"]["section_keys_all_of"]
        .as_array()
        .expect("section_keys_all_of should be an array")
        .iter()
        .map(|item| item.as_str().expect("section key should be string"))
        .collect();
    let none_of: Vec<&str> = fixture["prompt_inspect"]["section_keys_none_of"]
        .as_array()
        .expect("section_keys_none_of should be an array")
        .iter()
        .map(|item| item.as_str().expect("section key should be string"))
        .collect();

    assert_eq!(all_of, vec!["template_messages"]);
    assert_eq!(none_of, vec!["memory_structured_hits", "memory_chat_hits"]);
}
