use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportStartResponseContract {
    pub job_id: String,
    pub status: String,
    pub message: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportStartContracts {
    pub response_contract: ExportStartResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportStartMaterializeRequest {
    pub job_id: String,
}

pub fn export_start_contracts() -> ExportStartContracts {
    ExportStartContracts {
        response_contract: ExportStartResponseContract {
            job_id: "00000000-0000-0000-0000-000000000070".to_string(),
            status: "pending".to_string(),
            message: "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
                .to_string(),
        },
    }
}

pub fn materialize_export_start_response(job_id: &str) -> ExportStartResponseContract {
    ExportStartResponseContract {
        job_id: job_id.to_string(),
        status: "pending".to_string(),
        message: "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
            .to_string(),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{export_start_contracts, materialize_export_start_response};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn export_start_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_export_start_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(export_start_contracts()).expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn materialize_export_start_response_keeps_contract_message() {
        assert_eq!(
            materialize_export_start_response("00000000-0000-0000-0000-000000000070"),
            export_start_contracts().response_contract
        );
    }
}
