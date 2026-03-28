use std::path::Path;

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupInfoContract {
    pub filename: String,
    pub date: String,
    pub size_bytes: i64,
    pub size_human: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupListResponseContract {
    pub backups: Vec<BackupInfoContract>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupListContracts {
    pub response_contract: BackupListResponseContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupListFileContract {
    pub filename: String,
    pub size_bytes: i64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupListMaterializeRequest {
    pub backups: Vec<BackupListFileContract>,
}

pub fn backup_list_contracts() -> BackupListContracts {
    BackupListContracts {
        response_contract: BackupListResponseContract {
            backups: vec![
                BackupInfoContract {
                    filename: "2026-02-09.tar.gz".to_string(),
                    date: "2026-02-09".to_string(),
                    size_bytes: 2_097_152,
                    size_human: "2.0 MB".to_string(),
                },
                BackupInfoContract {
                    filename: "2026-02-08.tar.gz".to_string(),
                    date: "2026-02-08".to_string(),
                    size_bytes: 512,
                    size_human: "512 B".to_string(),
                },
            ],
        },
    }
}

pub fn backup_date_from_filename(filename: &str) -> String {
    if let Some(stripped) = filename.strip_suffix(".tar.gz") {
        return stripped.to_string();
    }

    Path::new(filename)
        .file_stem()
        .and_then(|stem| stem.to_str())
        .unwrap_or(filename)
        .to_string()
}

pub fn humanize_backup_size(size: i64) -> String {
    if size > 1024 * 1024 {
        return format!("{:.1} MB", size as f64 / 1024.0 / 1024.0);
    }
    if size > 1024 {
        return format!("{:.1} KB", size as f64 / 1024.0);
    }
    format!("{size} B")
}

pub fn public_backup_info(file: &BackupListFileContract) -> BackupInfoContract {
    BackupInfoContract {
        filename: file.filename.clone(),
        date: backup_date_from_filename(&file.filename),
        size_bytes: file.size_bytes,
        size_human: humanize_backup_size(file.size_bytes),
    }
}

pub fn materialize_backup_list_response(
    backups: &[BackupListFileContract],
) -> BackupListResponseContract {
    let mut sorted = backups.to_vec();
    sorted.sort_by(|left, right| right.filename.cmp(&left.filename));

    BackupListResponseContract {
        backups: sorted.iter().map(public_backup_info).collect(),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{BackupListFileContract, backup_list_contracts, materialize_backup_list_response};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn backup_list_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("backup_list_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let actual =
            serde_json::to_value(backup_list_contracts()).expect("contracts should serialize");
        assert_eq!(actual, json);
    }

    #[test]
    fn materialize_backup_list_response_matches_shared_truth_source() {
        let actual = materialize_backup_list_response(&[
            BackupListFileContract {
                filename: "2026-02-08.tar.gz".to_string(),
                size_bytes: 512,
            },
            BackupListFileContract {
                filename: "2026-02-09.tar.gz".to_string(),
                size_bytes: 2_097_152,
            },
        ]);
        assert_eq!(actual, backup_list_contracts().response_contract);
    }
}
