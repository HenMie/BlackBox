use crate::async_job_backup_job_status::EXPORT_FAILURE_MESSAGE;
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryJobContract {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<i64>,
    pub created_at: String,
    pub updated_at: String,
    pub error_message: Option<String>,
    pub export_file_exists: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct ExportHistoryRecordContract {
    pub job_id: String,
    pub status: String,
    pub filename: Option<String>,
    pub size_bytes: Option<i64>,
    pub created_at: String,
    pub updated_at: String,
    pub error_message: Option<String>,
    pub download_ready: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, utoipa::ToSchema)]
pub struct ExportHistoryResponseContract {
    pub exports: Vec<ExportHistoryRecordContract>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ExportHistoryMaterializeRequest {
    pub exports: Vec<ExportHistoryJobContract>,
}

pub fn public_export_history_error_message(job: &ExportHistoryJobContract) -> Option<String> {
    job.error_message
        .as_ref()
        .map(|_| EXPORT_FAILURE_MESSAGE.to_string())
}

pub fn public_export_history_record(job: &ExportHistoryJobContract) -> ExportHistoryRecordContract {
    ExportHistoryRecordContract {
        job_id: job.job_id.clone(),
        status: job.status.clone(),
        filename: job.filename.clone(),
        size_bytes: job.size_bytes,
        created_at: job.created_at.clone(),
        updated_at: job.updated_at.clone(),
        error_message: public_export_history_error_message(job),
        download_ready: job.status == "completed" && job.export_file_exists,
    }
}

pub fn materialize_export_history_response(
    exports: &[ExportHistoryJobContract],
) -> ExportHistoryResponseContract {
    ExportHistoryResponseContract {
        exports: exports.iter().map(public_export_history_record).collect(),
    }
}
