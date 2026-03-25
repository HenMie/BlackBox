use blackbox_runtime_kernel::contracts::AsyncJobStatus;
use serde::Deserialize;
use serde_json::Value;
use std::{fs, path::PathBuf};

fn fixture_path(file_name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join(file_name)
}

#[derive(Debug, Deserialize)]
struct RetryFixture {
    completed_result_keys: Vec<String>,
    cases: Vec<RetryCase>,
}

#[derive(Debug, Deserialize)]
struct RetryCase {
    name: String,
    initial_status: AsyncJobStatus,
    initial_attempts: u32,
    max_attempts: u32,
    scripted_outcomes: Vec<String>,
    expected_final_status: AsyncJobStatus,
    expected_attempts: u32,
    expected_result: Option<Value>,
    expected_error_message: Option<String>,
}

fn load_fixture() -> RetryFixture {
    let raw = fs::read_to_string(fixture_path("async_job_image_retry_contracts.json"))
        .expect("fixture should exist");
    serde_json::from_str(&raw).expect("fixture should be valid json")
}

#[test]
fn image_job_retry_cases_match_shared_truth_source_shapes() {
    let fixture = load_fixture();

    for case in &fixture.cases {
        assert!(
            matches!(
                case.initial_status,
                AsyncJobStatus::Pending | AsyncJobStatus::Failed
            ),
            "initial status should stay in retry-eligible states for {}",
            case.name
        );
        assert!(
            case.initial_attempts < case.max_attempts,
            "initial attempts should leave retry budget for {}",
            case.name
        );
        assert!(
            case.expected_attempts <= case.max_attempts,
            "expected attempts should not exceed retry budget for {}",
            case.name
        );

        let has_success = case
            .scripted_outcomes
            .iter()
            .any(|outcome| outcome == "success");
        let has_error = case
            .scripted_outcomes
            .iter()
            .any(|outcome| outcome == "error");
        assert!(
            has_success || has_error,
            "scripted outcomes should not be empty for {}",
            case.name
        );

        match case.expected_final_status {
            AsyncJobStatus::Completed => {
                assert_eq!(case.expected_error_message, None);
                let expected_result = case
                    .expected_result
                    .as_ref()
                    .expect("completed case should keep expected result payload");
                let result_object = expected_result
                    .as_object()
                    .expect("expected result should be an object");
                let mut result_keys: Vec<String> = result_object.keys().cloned().collect();
                result_keys.sort();
                let mut fixture_keys = fixture.completed_result_keys.clone();
                fixture_keys.sort();
                assert_eq!(
                    result_keys, fixture_keys,
                    "result keys mismatch for {}",
                    case.name
                );
            }
            AsyncJobStatus::Failed => {
                assert!(case.expected_result.is_none());
                assert!(case.expected_error_message.is_some());
            }
            other => panic!("unexpected terminal status in fixture: {other:?}"),
        }
    }
}

#[test]
fn image_job_completed_result_keys_are_stable() {
    let fixture = load_fixture();

    assert_eq!(
        fixture.completed_result_keys,
        vec![
            "media_asset_id".to_string(),
            "url".to_string(),
            "width".to_string(),
            "height".to_string(),
        ]
    );
}
