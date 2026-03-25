use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_visible_memory_recall_progress_error_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn visible_memory_recall_progress_error_subsets_match_shared_truth_source() {
    let fixture = fixture_json();
    let step_expectations = fixture["step_expectations"]
        .as_array()
        .expect("step_expectations should be an array");
    assert_eq!(step_expectations.len(), 3);

    let query_rewrite = &step_expectations[0]["subset"];
    assert_eq!(step_expectations[0]["step"].as_str(), Some("query_rewrite"));
    assert_eq!(query_rewrite["status"].as_str(), Some("error"));
    assert_eq!(
        query_rewrite["detail"]["error"].as_str(),
        Some("RuntimeError")
    );

    let embedding = &step_expectations[1]["subset"];
    assert_eq!(step_expectations[1]["step"].as_str(), Some("embedding"));
    assert_eq!(embedding["status"].as_str(), Some("error"));
    assert_eq!(embedding["detail"]["vector_status"].as_str(), Some("error"));
    assert_eq!(embedding["detail"]["error"].as_str(), Some("RuntimeError"));

    let structured_retrieval = &step_expectations[2]["subset"];
    assert_eq!(
        step_expectations[2]["step"].as_str(),
        Some("structured_retrieval")
    );
    assert_eq!(structured_retrieval["status"].as_str(), Some("error"));
    assert_eq!(
        structured_retrieval["detail"]["loaded_tables"]
            .as_array()
            .map(Vec::len),
        Some(0)
    );
    assert_eq!(
        structured_retrieval["detail"]["candidate_counts"],
        serde_json::json!({})
    );
    assert_eq!(
        structured_retrieval["detail"]["error"].as_str(),
        Some("RuntimeError")
    );
}

#[test]
fn visible_memory_recall_progress_error_done_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    let done = &fixture["done_subset"];
    assert_eq!(done["step"].as_str(), Some("done"));
    assert_eq!(done["status"].as_str(), Some("completed"));
    assert_eq!(done["detail"]["total_tables"].as_u64(), Some(0));
    assert_eq!(done["detail"]["total_vectors"].as_u64(), Some(0));
    assert_eq!(done["detail"]["chat_kept_count"].as_u64(), Some(0));
}
