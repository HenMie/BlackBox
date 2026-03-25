use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_thinking_reply_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn thinking_reply_transcript_has_expected_sequence_constraints() {
    let fixture = fixture_json();
    let transcript: Vec<&str> = fixture["thinking_reply"]
        .as_array()
        .expect("thinking_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();

    assert_eq!(transcript.len(), 6);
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
    assert!(positions["prompt_inspect"] < positions["thinking_chunk"]);
    assert!(positions["thinking_chunk"] < positions["content_chunk"]);
    assert!(positions["content_chunk"] < positions["token_usage"]);
    assert!(positions["token_usage"] < positions["done"]);
}

#[test]
fn thinking_chunk_subset_matches_focused_truth() {
    let fixture = fixture_json();
    let content = fixture["thinking_chunk"]["subset"]["content"]
        .as_str()
        .expect("thinking_chunk.content should be string");
    assert_eq!(content, "step 1");
    assert_eq!(
        fixture["thinking_chunk"]["subset"]["content"],
        Value::from(content)
    );
}
