use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_multi_content_reply_contracts.json")
}

fn fixture_json() -> serde_json::Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn multi_content_reply_transcript_has_expected_sequence_constraints() {
    let fixture = fixture_json();
    let transcript: Vec<&str> = fixture["multi_content_reply"]
        .as_array()
        .expect("multi_content_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();

    assert_eq!(transcript.len(), 6);
    assert_eq!(transcript[0], "message_start");
    assert_eq!(transcript[1], "prompt_inspect");
    assert_eq!(transcript[4], "token_usage");
    assert_eq!(transcript[5], "done");
    assert_eq!(
        transcript
            .iter()
            .filter(|event| **event == "content_chunk")
            .count(),
        2
    );
    assert_eq!(transcript[2], "content_chunk");
    assert_eq!(transcript[3], "content_chunk");
}

#[test]
fn multi_content_chunks_match_focused_truth() {
    let fixture = fixture_json();
    let content_sequence: Vec<&str> = fixture["multi_content_chunks"]["content_sequence"]
        .as_array()
        .expect("content_sequence should be an array")
        .iter()
        .map(|item| item.as_str().expect("content chunk should be string"))
        .collect();

    assert_eq!(content_sequence.len(), 2);
    assert_eq!(content_sequence[0], "hello ");
    assert_eq!(content_sequence[1], "world");
}
