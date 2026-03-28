use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join("chat_image_job_contracts.json")
}

fn fixture_json() -> Value {
    let raw = fs::read_to_string(fixture_path()).expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn image_job_transcripts_match_shared_truth_source() {
    let fixture = fixture_json();
    let expected = vec![
        "message_start",
        "prompt_inspect",
        "content_chunk",
        "image_job",
        "image_job",
        "token_usage",
        "done",
    ];

    let success: Vec<&str> = fixture["image_job_reply"]
        .as_array()
        .expect("image_job_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(success, expected);

    let failed: Vec<&str> = fixture["image_job_failed_reply"]
        .as_array()
        .expect("image_job_failed_reply should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(failed, expected);
}

#[test]
fn image_job_status_and_payload_contracts_match_shared_truth_source() {
    let fixture = fixture_json();

    let success_statuses: Vec<&str> = fixture["image_job"]["statuses"]
        .as_array()
        .expect("image_job.statuses should be an array")
        .iter()
        .map(|item| item.as_str().expect("status should be string"))
        .collect();
    assert_eq!(success_statuses, vec!["running", "completed"]);

    let failed_statuses: Vec<&str> = fixture["image_job_failed"]["statuses"]
        .as_array()
        .expect("image_job_failed.statuses should be an array")
        .iter()
        .map(|item| item.as_str().expect("status should be string"))
        .collect();
    assert_eq!(failed_statuses, vec!["running", "failed"]);

    let failed_subset = &fixture["image_job_failed"]["subset"];
    assert_eq!(
        failed_subset["error"].as_str(),
        Some("Image generation failed")
    );

    let success_subset = &fixture["image_job_success"]["subset"];
    assert_eq!(
        success_subset["media_asset_id"].as_str(),
        Some("00000000-0000-0000-0000-000000000123")
    );
    assert_eq!(
        success_subset["url"].as_str(),
        Some("/v1/media/00000000-0000-0000-0000-000000000123")
    );
}

#[test]
fn candidate_write_stop_line_contract_matches_shared_truth_source() {
    let fixture = fixture_json();
    let stop_line = &fixture["candidate_write_stop_line"];

    let transcript: Vec<&str> = stop_line["transcript"]
        .as_array()
        .expect("candidate_write_stop_line.transcript should be an array")
        .iter()
        .map(|item| item.as_str().expect("transcript item should be string"))
        .collect();
    assert_eq!(
        transcript,
        vec![
            "message_start",
            "prompt_inspect",
            "content_chunk",
            "image_job",
            "image_job",
            "token_usage",
            "done",
        ]
    );

    let statuses: Vec<&str> = stop_line["image_job_statuses"]
        .as_array()
        .expect("candidate_write_stop_line.image_job_statuses should be an array")
        .iter()
        .map(|item| item.as_str().expect("status should be string"))
        .collect();
    assert_eq!(statuses, vec!["running", "completed"]);

    let persisted_contents: Vec<&str> = stop_line["persisted_final_contents"]
        .as_array()
        .expect("candidate_write_stop_line.persisted_final_contents should be an array")
        .iter()
        .map(|item| item.as_str().expect("persisted content should be string"))
        .collect();
    assert_eq!(persisted_contents, vec![""]);

    assert_eq!(stop_line["persist_call_count"].as_u64(), Some(1));
    assert_eq!(stop_line["rollback_count"].as_u64(), Some(1));
    assert_eq!(stop_line["candidate_message_start_calls"].as_u64(), Some(1));
    assert_eq!(
        stop_line["record_candidate_token_usage_calls"].as_u64(),
        Some(1)
    );
    assert_eq!(stop_line["safe_record_usage_calls"].as_u64(), Some(0));
}
