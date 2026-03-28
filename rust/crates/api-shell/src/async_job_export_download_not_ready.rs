use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportDownloadNotReadyDetailContract {
    pub status_code: u16,
    pub detail_template: String,
    pub non_completed_statuses: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExportDownloadNotReadyContracts {
    pub not_ready: ExportDownloadNotReadyDetailContract,
}

pub fn export_download_not_ready_contracts() -> ExportDownloadNotReadyContracts {
    ExportDownloadNotReadyContracts {
        not_ready: ExportDownloadNotReadyDetailContract {
            status_code: 400,
            detail_template: "Export not ready, status: {status}".to_string(),
            non_completed_statuses: vec![
                "pending".to_string(),
                "running".to_string(),
                "failed".to_string(),
                "cancelled".to_string(),
            ],
        },
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::export_download_not_ready_contracts;

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn export_download_not_ready_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_export_download_not_ready_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual = serde_json::to_value(export_download_not_ready_contracts())
            .expect("contracts should serialize");
        assert_eq!(actual, json);
    }
}
