use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_visible_memory_trigger_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn visible_memory_trigger_transcript_matches_shared_truth_source() {
    let fixture = fixture_json();
    let transcript: Vec<&str> = fixture["visible_memory_trigger_reply"]
        .as_array()
        .expect("visible_memory_trigger_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(
        transcript,
        vec![
            "message_start",
            "memory_recall_progress",
            "memory_recall_progress",
            "memory_recall_progress",
            "memory_recall_progress",
            "memory_recall_progress",
            "memory_recall_progress",
            "memory_recall_progress",
            "memory_recall_progress",
            "memory_trigger",
            "memory_recall_progress",
            "prompt_inspect",
            "content_chunk",
            "token_usage",
            "done"
        ]
    );
}

#[test]
fn visible_memory_trigger_steps_match_shared_truth_source() {
    let fixture = fixture_json();
    let steps: Vec<&str> = fixture["memory_recall_steps"]
        .as_array()
        .expect("memory_recall_steps should be an array")
        .iter()
        .map(|item| item.as_str().expect("step should be string"))
        .collect();
    assert_eq!(
        steps,
        vec![
            "query_rewrite",
            "embedding",
            "structured_retrieval",
            "vector_retrieval",
            "structured_rerank",
            "chat_rerank",
            "chunk_context",
            "recent_summary",
            "done"
        ]
    );
}

#[test]
fn visible_memory_trigger_payload_contract_matches_shared_truth_source() {
    let fixture = fixture_json();
    let subset = &fixture["memory_trigger"]["subset"];
    assert_eq!(subset["tables_loaded"].as_bool(), Some(true));
    assert_eq!(subset["vector_hit_count"].as_u64(), Some(3));
    assert_eq!(subset["chat_kept_count"].as_u64(), Some(3));
    assert_eq!(subset["chunk_context_count"].as_u64(), Some(2));
    assert_eq!(subset["recent_summary_count"].as_u64(), Some(2));
    assert_eq!(subset["vector_status"].as_str(), Some("ready"));
    assert_eq!(subset["query_rewritten"].as_bool(), Some(true));

    let loaded_tables: Vec<&str> = fixture["memory_trigger"]["loaded_tables_all_of"]
        .as_array()
        .expect("loaded_tables_all_of should be an array")
        .iter()
        .map(|item| item.as_str().expect("loaded table should be string"))
        .collect();
    assert_eq!(
        loaded_tables,
        vec![
            "world_anchor",
            "mental_state",
            "characters",
            "chat_summaries",
            "events",
            "tasks"
        ]
    );
}
