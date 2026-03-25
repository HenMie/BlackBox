use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_visible_memory_trigger_error_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn visible_memory_trigger_error_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    let subset = &fixture["memory_trigger"]["subset"];
    assert_eq!(subset["tables_loaded"].as_bool(), Some(false));
    assert_eq!(subset["vector_hit_count"].as_u64(), Some(0));
    assert_eq!(subset["chat_kept_count"].as_u64(), Some(0));
    assert_eq!(subset["chunk_context_count"].as_u64(), Some(0));
    assert_eq!(subset["recent_summary_count"].as_u64(), Some(0));
    assert_eq!(subset["vector_status"].as_str(), Some("error"));
    assert_eq!(subset["query_rewritten"].as_bool(), Some(true));
}

#[test]
fn visible_memory_trigger_error_loaded_tables_are_empty() {
    let fixture = fixture_json();
    let loaded_tables = fixture["memory_trigger"]["loaded_tables"]
        .as_array()
        .expect("loaded_tables should be an array");
    assert!(loaded_tables.is_empty());
}
