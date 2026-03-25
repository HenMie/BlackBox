use serde::Serialize;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct AsyncJobRequiredModelFieldsContract {
    pub required_model_fields: Vec<&'static str>,
}

pub fn async_job_required_model_fields_contract() -> AsyncJobRequiredModelFieldsContract {
    AsyncJobRequiredModelFieldsContract {
        required_model_fields: vec![
            "job_type",
            "status",
            "payload",
            "result",
            "attempts",
            "max_attempts",
            "error_message",
        ],
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::async_job_required_model_fields_contract;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn async_job_required_model_fields_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_required_model_fields_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual = serde_json::to_value(async_job_required_model_fields_contract())
            .expect("contract should serialize");
        assert_eq!(actual, json);
    }
}
