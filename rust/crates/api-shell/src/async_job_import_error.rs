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

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportErrorMaterializedDetailContract {
    pub status_code: u16,
    pub detail: String,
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

pub fn materialize_import_invalid_archive_detail() -> ImportErrorMaterializedDetailContract {
    let contracts = import_error_contracts();
    ImportErrorMaterializedDetailContract {
        status_code: contracts.invalid_archive.status_code,
        detail: contracts.invalid_archive.detail,
    }
}

pub fn materialize_import_archive_too_large_detail() -> ImportErrorMaterializedDetailContract {
    let contracts = import_error_contracts();
    ImportErrorMaterializedDetailContract {
        status_code: contracts.archive_too_large.status_code,
        detail: contracts.archive_too_large.detail,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        import_error_contracts, materialize_import_archive_too_large_detail,
        materialize_import_invalid_archive_detail,
    };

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

    #[test]
    fn materialize_import_error_details_reuse_contracts() {
        let contracts = import_error_contracts();
        assert_eq!(
            materialize_import_invalid_archive_detail(),
            super::ImportErrorMaterializedDetailContract {
                status_code: contracts.invalid_archive.status_code,
                detail: contracts.invalid_archive.detail,
            }
        );
        let contracts = import_error_contracts();
        assert_eq!(
            materialize_import_archive_too_large_detail(),
            super::ImportErrorMaterializedDetailContract {
                status_code: contracts.archive_too_large.status_code,
                detail: contracts.archive_too_large.detail,
            }
        );
    }
}
