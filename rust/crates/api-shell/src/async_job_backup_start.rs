use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupStartResponseContract {
    pub job_id: String,
    pub status: String,
    pub message: String,
    pub target_date: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupStartContracts {
    pub response_contract: BackupStartResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupStartMaterializeRequest {
    pub job_id: String,
    pub target_date: String,
}

pub fn backup_start_contracts() -> BackupStartContracts {
    BackupStartContracts {
        response_contract: BackupStartResponseContract {
            job_id: "00000000-0000-0000-0000-000000000070".to_string(),
            status: "pending".to_string(),
            message: "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}."
                .to_string(),
            target_date: "2026-04-15".to_string(),
        },
    }
}

pub fn materialize_backup_start_response(
    job_id: &str,
    target_date: &str,
) -> BackupStartResponseContract {
    BackupStartResponseContract {
        job_id: job_id.to_string(),
        status: "pending".to_string(),
        message: "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}."
            .to_string(),
        target_date: target_date.to_string(),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{backup_start_contracts, materialize_backup_start_response};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn backup_start_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_backup_start_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(backup_start_contracts()).expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn materialize_backup_start_response_keeps_contract_message() {
        assert_eq!(
            materialize_backup_start_response("00000000-0000-0000-0000-000000000070", "2026-04-15",),
            backup_start_contracts().response_contract
        );
    }
}
