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
fn hidden_memory_recall_transcript_has_expected_shape() {
    let fixture = hidden_fixture();
    let transcript: Vec<&str> = fixture["hidden_memory_recall_reply"]
        .as_array()
        .expect("hidden_memory_recall_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();

    assert_eq!(transcript.len(), 5);
    assert!(transcript.iter().all(|item| !item.is_empty()));

    let unique: std::collections::HashSet<&str> = transcript.iter().copied().collect();
    assert_eq!(unique.len(), transcript.len());
}

#[test]
fn hidden_memory_recall_forbidden_events_are_self_consistent() {
    let fixture = hidden_fixture();
    let transcript: std::collections::HashSet<&str> = fixture["hidden_memory_recall_reply"]
        .as_array()
        .expect("hidden_memory_recall_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();

    let forbidden: Vec<&str> = fixture["forbidden_events"]
        .as_array()
        .expect("forbidden_events should be an array")
        .iter()
        .map(|item| item.as_str().expect("forbidden event should be string"))
        .collect();

    assert_eq!(forbidden.len(), 2);
    assert!(forbidden.iter().all(|item| !item.is_empty()));

    let unique: std::collections::HashSet<&str> = forbidden.iter().copied().collect();
    assert_eq!(unique.len(), forbidden.len());
    assert!(unique.is_disjoint(&transcript));
}
