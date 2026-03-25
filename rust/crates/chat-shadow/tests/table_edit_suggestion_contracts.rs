use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_table_edit_suggestion_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn table_edit_suggestion_transcript_matches_shared_truth_source() {
    let fixture = fixture_json();
    let transcript: Vec<&str> = fixture["table_edit_reply"]
        .as_array()
        .expect("table_edit_reply should be an array")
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
            "table_edit_suggestion",
            "done",
        ]
    );
}

#[test]
fn table_edit_suggestion_payload_matches_shared_truth_source() {
    let fixture = fixture_json();
    let subset = &fixture["table_edit_suggestion"]["subset"];
    let instructions = subset["instructions"]
        .as_array()
        .expect("instructions should be an array");
    assert_eq!(instructions.len(), 1);

    let instruction = &instructions[0];
    assert_eq!(instruction["op"], Value::from("insert_row"));
    assert_eq!(instruction["table"], Value::from("events"));
    assert_eq!(instruction["values"]["title"], Value::from("Tea"));

    let ops: Vec<&str> = fixture["table_edit_suggestion"]["instruction_ops"]
        .as_array()
        .expect("instruction_ops should be an array")
        .iter()
        .map(|item| item.as_str().expect("op should be string"))
        .collect();
    assert_eq!(ops, vec!["insert_row"]);

    let tables: Vec<&str> = fixture["table_edit_suggestion"]["instruction_tables"]
        .as_array()
        .expect("instruction_tables should be an array")
        .iter()
        .map(|item| item.as_str().expect("table should be string"))
        .collect();
    assert_eq!(tables, vec!["events"]);

    let titles: Vec<&str> = fixture["table_edit_suggestion"]["instruction_titles"]
        .as_array()
        .expect("instruction_titles should be an array")
        .iter()
        .map(|item| item.as_str().expect("title should be string"))
        .collect();
    assert_eq!(titles, vec!["Tea"]);
}
