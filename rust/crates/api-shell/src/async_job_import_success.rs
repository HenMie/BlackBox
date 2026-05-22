use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportSuccessResponseContract {
    pub job_id: String,
    pub status: String,
    pub message: String,
    pub warnings: Option<Vec<String>>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportSuccessContracts {
    pub response_contract: ImportSuccessResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportSuccessMaterializeRequest {
    pub job_id: Uuid,
    pub message: String,
    pub warnings: Option<Vec<String>>,
}

pub fn import_success_contracts() -> ImportSuccessContracts {
    ImportSuccessContracts {
        response_contract: ImportSuccessResponseContract {
            job_id: "00000000-0000-0000-0000-000000000070".to_string(),
            status: "completed".to_string(),
            message: "Import (replace) completed".to_string(),
            warnings: Some(vec![
                "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
                    .to_string(),
            ]),
        },
    }
}

pub fn materialize_import_success_response(
    job_id: &str,
    message: &str,
    warnings: Option<Vec<String>>,
) -> ImportSuccessResponseContract {
    ImportSuccessResponseContract {
        job_id: job_id.to_string(),
        status: "completed".to_string(),
        message: message.to_string(),
        warnings,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{import_success_contracts, materialize_import_success_response};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn import_success_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_import_success_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(import_success_contracts()).expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn materialize_import_success_response_keeps_contract_shape() {
        let contract = import_success_contracts().response_contract;
        assert_eq!(
            materialize_import_success_response(
                &contract.job_id,
                &contract.message,
                contract.warnings.clone(),
            ),
            contract
        );
    }
}
