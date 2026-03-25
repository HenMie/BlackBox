use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_error_payload_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn error_reply_transcript_matches_shared_truth_source() {
    let fixture = fixture_json();
    let transcript: Vec<&str> = fixture["error_reply"]
        .as_array()
        .expect("error_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(transcript, vec!["message_start", "error", "done"]);
}

#[test]
fn error_payload_contract_matches_shared_truth_source() {
    let fixture = fixture_json();
    assert_eq!(
        fixture["error_payload"]["error_contains"].as_str(),
        Some("at least one non-empty user message")
    );
}
