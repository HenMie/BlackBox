use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreStartResponseContract {
    pub job_id: String,
    pub status: String,
    pub message: String,
    pub warnings: Option<Vec<String>>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreStartContracts {
    pub response_contract: RestoreStartResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreStartMaterializeRequest {
    pub job_id: Uuid,
}

pub fn restore_start_contracts() -> RestoreStartContracts {
    RestoreStartContracts {
        response_contract: RestoreStartResponseContract {
            job_id: "00000000-0000-0000-0000-000000000070".to_string(),
            status: "pending".to_string(),
            message: "Restore job started. Your data will be read-only during restore.".to_string(),
            warnings: None,
        },
    }
}

pub fn materialize_restore_start_response(job_id: &str) -> RestoreStartResponseContract {
    RestoreStartResponseContract {
        job_id: job_id.to_string(),
        status: "pending".to_string(),
        message: "Restore job started. Your data will be read-only during restore.".to_string(),
        warnings: None,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{materialize_restore_start_response, restore_start_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn restore_start_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_restore_start_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(restore_start_contracts()).expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn materialize_restore_start_response_keeps_contract_message() {
        assert_eq!(
            materialize_restore_start_response("00000000-0000-0000-0000-000000000070"),
            restore_start_contracts().response_contract
        );
    }
}
