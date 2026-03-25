use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_basic_text_reply_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn basic_text_reply_transcript_has_expected_sequence_constraints() {
    let fixture = fixture_json();
    let transcript: Vec<&str> = fixture["basic_text_reply"]
        .as_array()
        .expect("basic_text_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();

    assert_eq!(transcript.len(), 5);
    assert!(transcript.iter().all(|item| !item.is_empty()));

    let unique: std::collections::HashSet<&str> = transcript.iter().copied().collect();
    assert_eq!(unique.len(), transcript.len());

    let positions: std::collections::HashMap<&str, usize> = transcript
        .iter()
        .copied()
        .enumerate()
        .map(|(index, event)| (event, index))
        .collect();

    assert_eq!(positions.get("message_start"), Some(&0));
    assert_eq!(positions.get("done"), Some(&(transcript.len() - 1)));
    assert!(positions["message_start"] < positions["prompt_inspect"]);
    assert!(positions["prompt_inspect"] < positions["content_chunk"]);
    assert!(positions["content_chunk"] < positions["token_usage"]);
    assert!(positions["token_usage"] < positions["done"]);
}

#[test]
fn basic_text_reply_message_start_subset_matches_focused_truth() {
    let fixture = fixture_json();
    let role = fixture["message_start"]["subset"]["role"]
        .as_str()
        .expect("message_start.role should be string");
    assert_eq!(role, "assistant");
    assert_eq!(
        fixture["message_start"]["subset"]["role"],
        Value::from("assistant")
    );
}
