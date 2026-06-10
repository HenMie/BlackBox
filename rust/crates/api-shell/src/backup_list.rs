use std::path::Path;

use chrono::NaiveDate;
use serde::{Deserialize, Serialize};

use crate::cleanup_handoff_evidence::{
    CleanupPartialArtifactWriteObservationContract, CleanupPartialArtifactWriteObservationRequest,
    materialize_cleanup_partial_artifact_write_observation,
};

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

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupArtifactCleanupEvidenceRequest {
    pub backup: BackupListFileContract,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackupArtifactCleanupEvidenceContract {
    pub partial_observation: CleanupPartialArtifactWriteObservationContract,
    pub filename: String,
    pub size_bytes: i64,
    pub rust_write_ready: bool,
    pub rust_discover_or_serve_ready: bool,
    pub cleanup_handoff_ready: bool,
    pub owner_boundary: String,
    pub stop_line: String,
}

pub const BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE: &str = "Backup artifact cleanup evidence is Rust evidence-matrix prep only: it records one Rust-visible backup archive as backup_artifact write/discover evidence while intentionally leaving old-owner stop-writing, old-cleaner disablement, rollback discoverability, external sign-off, cleanup handoff, storage/artifact handoff, broad /api cutover, and Python retirement unproven.";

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

fn is_backup_archive_basename_tar_gz(filename: &str) -> bool {
    filename.ends_with(".tar.gz")
        && !filename.contains('/')
        && !filename.contains('\\')
        && filename != ".tar.gz"
}

fn is_backup_archive_cleanup_evidence_filename(filename: &str) -> bool {
    let Some(date) = filename.strip_suffix(".tar.gz") else {
        return false;
    };
    is_backup_archive_basename_tar_gz(filename)
        && date.len() == "YYYY-MM-DD".len()
        && date
            .chars()
            .enumerate()
            .all(|(index, character)| match index {
                4 | 7 => character == '-',
                _ => character.is_ascii_digit(),
            })
        && NaiveDate::parse_from_str(date, "%Y-%m-%d").is_ok()
}

pub fn materialize_backup_artifact_cleanup_evidence(
    request: &BackupArtifactCleanupEvidenceRequest,
) -> Result<BackupArtifactCleanupEvidenceContract, &'static str> {
    if !request.backup.filename.ends_with(".tar.gz") {
        return Err("backup artifact filename must end with .tar.gz");
    }
    if !is_backup_archive_basename_tar_gz(&request.backup.filename) {
        return Err("backup artifact filename must be a basename .tar.gz");
    }
    if !is_backup_archive_cleanup_evidence_filename(&request.backup.filename) {
        return Err("backup artifact filename must be a YYYY-MM-DD .tar.gz archive");
    }
    if request.backup.size_bytes <= 0 {
        return Err("backup artifact size_bytes must be positive");
    }

    let partial_observation = materialize_cleanup_partial_artifact_write_observation(
        CleanupPartialArtifactWriteObservationRequest {
            artifact_class: "backup_artifact".to_string(),
            rust_write_evidence_ref: format!(
                "backup_archive:{}:{}",
                request.backup.filename, request.backup.size_bytes
            ),
            rust_discover_or_serve_evidence_ref: format!(
                "backup_list_visible:{}:{}",
                request.backup.filename,
                public_backup_info(&request.backup).size_human
            ),
        },
    )?;

    Ok(BackupArtifactCleanupEvidenceContract {
        partial_observation,
        filename: request.backup.filename.clone(),
        size_bytes: request.backup.size_bytes,
        rust_write_ready: true,
        rust_discover_or_serve_ready: true,
        cleanup_handoff_ready: false,
        owner_boundary: "Rust backup artifact list evidence below Python storage cleanup authority"
            .to_string(),
        stop_line: BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE.to_string(),
    })
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE, BackupArtifactCleanupEvidenceRequest,
        BackupListFileContract, backup_list_contracts,
        materialize_backup_artifact_cleanup_evidence, materialize_backup_list_response,
    };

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

    #[test]
    fn materializes_backup_artifact_cleanup_evidence_as_partial_matrix_entry() {
        let evidence =
            materialize_backup_artifact_cleanup_evidence(&BackupArtifactCleanupEvidenceRequest {
                backup: BackupListFileContract {
                    filename: "2026-02-09.tar.gz".to_string(),
                    size_bytes: 2_097_152,
                },
            })
            .expect("backup artifact evidence should materialize");

        assert_eq!(evidence.filename, "2026-02-09.tar.gz");
        assert_eq!(evidence.size_bytes, 2_097_152);
        assert!(evidence.rust_write_ready);
        assert!(evidence.rust_discover_or_serve_ready);
        assert!(!evidence.cleanup_handoff_ready);
        assert_eq!(
            evidence.partial_observation.observation.artifact_class,
            "backup_artifact"
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .rust_write_evidence_ref
                .contains("backup_archive:2026-02-09.tar.gz")
        );
        assert!(
            evidence
                .partial_observation
                .observation
                .old_owner_stop_writing_evidence_ref
                .is_empty()
        );
        assert!(!evidence.partial_observation.old_owner_stop_writing_ready);
        assert!(!evidence.partial_observation.cleanup_handoff_ready);
        assert!(
            evidence
                .owner_boundary
                .contains("Python storage cleanup authority")
        );
        assert_eq!(
            evidence.stop_line,
            BACKUP_ARTIFACT_CLEANUP_EVIDENCE_STOP_LINE
        );
        assert!(evidence.stop_line.contains("old-owner stop-writing"));
        assert!(evidence.stop_line.contains("storage/artifact handoff"));
        assert!(evidence.stop_line.contains("Python retirement"));
    }

    #[test]
    fn rejects_backup_artifact_cleanup_evidence_for_non_archive_or_empty_file() {
        let wrong_extension =
            materialize_backup_artifact_cleanup_evidence(&BackupArtifactCleanupEvidenceRequest {
                backup: BackupListFileContract {
                    filename: "2026-02-09.zip".to_string(),
                    size_bytes: 2_097_152,
                },
            })
            .expect_err("non tarball backup should fail");
        assert_eq!(
            wrong_extension,
            "backup artifact filename must end with .tar.gz"
        );

        let nested_path =
            materialize_backup_artifact_cleanup_evidence(&BackupArtifactCleanupEvidenceRequest {
                backup: BackupListFileContract {
                    filename: "../2026-02-09.tar.gz".to_string(),
                    size_bytes: 2_097_152,
                },
            })
            .expect_err("path-shaped backup artifact filename should fail");
        assert_eq!(
            nested_path,
            "backup artifact filename must be a basename .tar.gz"
        );

        let manual_archive =
            materialize_backup_artifact_cleanup_evidence(&BackupArtifactCleanupEvidenceRequest {
                backup: BackupListFileContract {
                    filename: "manual-copy.tar.gz".to_string(),
                    size_bytes: 2_097_152,
                },
            })
            .expect_err("manual backup tarball should not count as backup artifact evidence");
        assert_eq!(
            manual_archive,
            "backup artifact filename must be a YYYY-MM-DD .tar.gz archive"
        );

        let invalid_date =
            materialize_backup_artifact_cleanup_evidence(&BackupArtifactCleanupEvidenceRequest {
                backup: BackupListFileContract {
                    filename: "2026-02-30.tar.gz".to_string(),
                    size_bytes: 2_097_152,
                },
            })
            .expect_err("invalid dated backup should not count as backup artifact evidence");
        assert_eq!(
            invalid_date,
            "backup artifact filename must be a YYYY-MM-DD .tar.gz archive"
        );

        let empty_file =
            materialize_backup_artifact_cleanup_evidence(&BackupArtifactCleanupEvidenceRequest {
                backup: BackupListFileContract {
                    filename: "2026-02-09.tar.gz".to_string(),
                    size_bytes: 0,
                },
            })
            .expect_err("empty backup should fail");
        assert_eq!(empty_file, "backup artifact size_bytes must be positive");
    }
}
