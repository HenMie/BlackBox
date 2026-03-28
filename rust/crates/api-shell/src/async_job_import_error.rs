use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportErrorDetailContract {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportErrorContracts {
    pub invalid_archive: ImportErrorDetailContract,
    pub archive_too_large: ImportErrorDetailContract,
}

pub fn import_error_contracts() -> ImportErrorContracts {
    ImportErrorContracts {
        invalid_archive: ImportErrorDetailContract {
            status_code: 400,
            detail: "File must be a .tar.gz archive".to_string(),
        },
        archive_too_large: ImportErrorDetailContract {
            status_code: 400,
            detail: "Archive too large (max 500MB)".to_string(),
        },
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::import_error_contracts;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn import_error_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_import_error_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(import_error_contracts()).expect("contracts should serialize");
        assert_eq!(actual, json);
    }
}
