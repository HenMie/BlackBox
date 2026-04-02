use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreErrorDetailContract {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreErrorContracts {
    pub backup_not_found: RestoreErrorDetailContract,
}

pub fn restore_error_contracts() -> RestoreErrorContracts {
    RestoreErrorContracts {
        backup_not_found: RestoreErrorDetailContract {
            status_code: 404,
            detail: "Backup not found".to_string(),
        },
    }
}

pub fn materialize_restore_backup_not_found_detail() -> RestoreErrorDetailContract {
    restore_error_contracts().backup_not_found
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{materialize_restore_backup_not_found_detail, restore_error_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn restore_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_restore_error_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(restore_error_contracts()).expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn materialize_restore_backup_not_found_detail_reuses_contract() {
        assert_eq!(
            materialize_restore_backup_not_found_detail(),
            restore_error_contracts().backup_not_found
        );
    }
}
