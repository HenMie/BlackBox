use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_memory_update_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn memory_update_transcript_matches_shared_truth_source() {
    let fixture = fixture_json();
    let expected = vec![
        "message_start",
        "prompt_inspect",
        "content_chunk",
        "memory_update",
        "token_usage",
        "done",
    ];
    let transcript: Vec<&str> = fixture["memory_update_reply"]
        .as_array()
        .expect("memory_update_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(transcript, expected);
}

#[test]
fn memory_update_payload_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    let subset = &fixture["memory_update"]["subset"];
    assert_eq!(subset["status"].as_str(), Some("enqueued"));
}
