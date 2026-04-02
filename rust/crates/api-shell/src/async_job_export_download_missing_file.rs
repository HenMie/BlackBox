use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportDownloadMissingFileDetailContract {
    pub status_code: u16,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportDownloadMissingFileContracts {
    pub missing_file: ExportDownloadMissingFileDetailContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportDownloadMissingFileMaterializedDetailContract {
    pub status_code: u16,
    pub detail: String,
}

pub fn export_download_missing_file_contracts() -> ExportDownloadMissingFileContracts {
    ExportDownloadMissingFileContracts {
        missing_file: ExportDownloadMissingFileDetailContract {
            status_code: 404,
            detail: "Export file not found on disk".to_string(),
        },
    }
}

pub fn materialize_export_download_missing_file_detail()
-> ExportDownloadMissingFileMaterializedDetailContract {
    let contracts = export_download_missing_file_contracts();
    ExportDownloadMissingFileMaterializedDetailContract {
        status_code: contracts.missing_file.status_code,
        detail: contracts.missing_file.detail,
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        export_download_missing_file_contracts, materialize_export_download_missing_file_detail,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn export_download_missing_file_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_export_download_missing_file_error_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual = serde_json::to_value(export_download_missing_file_contracts())
            .expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn materialize_export_download_missing_file_detail_reuses_contract() {
        assert_eq!(
            materialize_export_download_missing_file_detail(),
            super::ExportDownloadMissingFileMaterializedDetailContract {
                status_code: 404,
                detail: "Export file not found on disk".to_string(),
            }
        );
    }
}
