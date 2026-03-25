use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_visible_memory_recall_progress_success_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn visible_memory_recall_progress_steps_match_shared_truth_source() {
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
fn visible_memory_recall_progress_success_subsets_match_shared_truth_source() {
    let fixture = fixture_json();
    let step_expectations = fixture["step_expectations"]
        .as_array()
        .expect("step_expectations should be an array");
    assert_eq!(step_expectations.len(), 4);

    let structured_rerank = &step_expectations[0]["subset"];
    assert_eq!(
        step_expectations[0]["step"].as_str(),
        Some("structured_rerank")
    );
    assert_eq!(structured_rerank["status"].as_str(), Some("completed"));
    assert_eq!(
        structured_rerank["detail"]["candidate_counts"]["characters"].as_u64(),
        Some(2)
    );
    assert_eq!(
        structured_rerank["detail"]["candidate_counts"]["events"].as_u64(),
        Some(1)
    );
    assert_eq!(
        structured_rerank["detail"]["candidate_counts"]["tasks"].as_u64(),
        Some(1)
    );
    assert_eq!(
        structured_rerank["detail"]["kept_counts"]["characters"].as_u64(),
        Some(2)
    );
    assert_eq!(
        structured_rerank["detail"]["kept_counts"]["events"].as_u64(),
        Some(1)
    );
    assert_eq!(
        structured_rerank["detail"]["kept_counts"]["tasks"].as_u64(),
        Some(1)
    );
    assert_eq!(structured_rerank["detail"]["total_kept"].as_u64(), Some(4));

    let chat_rerank = &step_expectations[1]["subset"];
    assert_eq!(step_expectations[1]["step"].as_str(), Some("chat_rerank"));
    assert_eq!(chat_rerank["status"].as_str(), Some("completed"));
    assert_eq!(chat_rerank["detail"]["candidate_count"].as_u64(), Some(3));
    assert_eq!(chat_rerank["detail"]["kept_count"].as_u64(), Some(3));

    let chunk_context = &step_expectations[2]["subset"];
    assert_eq!(step_expectations[2]["step"].as_str(), Some("chunk_context"));
    assert_eq!(chunk_context["status"].as_str(), Some("completed"));
    assert_eq!(chunk_context["detail"]["summary_count"].as_u64(), Some(2));

    let recent_summary = &step_expectations[3]["subset"];
    assert_eq!(
        step_expectations[3]["step"].as_str(),
        Some("recent_summary")
    );
    assert_eq!(recent_summary["status"].as_str(), Some("completed"));
    assert_eq!(recent_summary["detail"]["summary_count"].as_u64(), Some(2));
}

#[test]
fn visible_memory_recall_progress_done_subset_matches_shared_truth_source() {
    let fixture = fixture_json();
    let done = &fixture["done_subset"];
    assert_eq!(done["step"].as_str(), Some("done"));
    assert_eq!(done["status"].as_str(), Some("completed"));
    assert_eq!(done["detail"]["total_tables"].as_u64(), Some(6));
    assert_eq!(done["detail"]["total_vectors"].as_u64(), Some(3));
    assert_eq!(done["detail"]["chat_kept_count"].as_u64(), Some(3));
}
