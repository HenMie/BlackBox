use std::{fs, io::Write, path::Path as StdPath, sync::Arc};

use axum::{
    Json,
    body::Body,
    extract::{DefaultBodyLimit, FromRequest, Multipart, Path, Query, Request, State},
    http::{HeaderValue, StatusCode, header},
    response::Response,
};
use serde::Deserialize;
use tower::ServiceExt;
use tower_http::services::ServeFile;
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;
use crate::candidate_write::{
    RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR, is_restore_archive_filename,
};
use crate::{
    AsyncJobBackupStatusLookupError, AsyncJobBackupStatusLookupPort,
    AsyncJobBackupStatusLookupRequest, AsyncJobBackupStatusResponseContract,
    AsyncJobExportHistoryLookupPort, BackupListLookupPort, BackupListLookupRequest,
    BackupListResponseContract, CandidateExportStartRequest, CandidateImportExecuteRequest,
    CandidateRestoreStartRequest, CandidateWriteError, CandidateWritePort,
    ExportDownloadMaterializedDetailContract, ExportDownloadMissingFileMaterializedDetailContract,
    ExportHistoryLookupError, ExportHistoryLookupRequest, ExportHistoryResponseContract,
    ExportStartResponseContract, ImportSuccessResponseContract, RestoreStartResponseContract,
    async_job_backup_job_status_contracts, materialize_async_job_backup_status,
    materialize_backup_list_response, materialize_export_download_missing_file_detail,
    materialize_export_download_not_ready_detail, materialize_export_history_response,
    materialize_export_start_response, materialize_import_archive_too_large_detail,
    materialize_import_invalid_archive_detail, materialize_import_success_response,
    materialize_restore_backup_not_found_detail, materialize_restore_start_response,
};

fn backup_job_status_lookup_service(
    state: &AppState,
) -> Result<Arc<dyn AsyncJobBackupStatusLookupPort>, ApiError> {
    state
        .backup_job_status_lookup
        .clone()
        .ok_or_else(|| ApiError::internal("backup job status lookup service is not configured"))
}

fn export_history_lookup_service(
    state: &AppState,
) -> Result<Arc<dyn AsyncJobExportHistoryLookupPort>, ApiError> {
    state
        .export_history_lookup
        .clone()
        .ok_or_else(|| ApiError::internal("export history lookup service is not configured"))
}

fn backup_list_lookup_service(state: &AppState) -> Result<Arc<dyn BackupListLookupPort>, ApiError> {
    state
        .backup_list_lookup
        .clone()
        .ok_or_else(|| ApiError::internal("backup list lookup service is not configured"))
}

fn candidate_write_service(state: &AppState) -> Result<Arc<dyn CandidateWritePort>, ApiError> {
    state
        .candidate_write
        .clone()
        .ok_or_else(|| ApiError::internal("candidate write service is not configured"))
}

const MAX_IMPORT_SIZE_BYTES: usize = 500 * 1024 * 1024;
const PUBLIC_IMPORT_MULTIPART_ENVELOPE_BYTES: usize = 1024 * 1024;

fn import_upload_size_limit_bytes() -> Result<usize, ApiError> {
    MAX_IMPORT_SIZE_BYTES
        .checked_add(PUBLIC_IMPORT_MULTIPART_ENVELOPE_BYTES)
        .ok_or_else(|| ApiError::internal("Failed to compute import size limit"))
}

fn import_tmp_filename(user_id: Uuid) -> String {
    format!("import-{user_id}-{}.tar.gz", Uuid::new_v4())
}

fn import_tmp_path(state: &AppState, filename: &str) -> std::path::PathBuf {
    std::path::PathBuf::from(&state.storage_path)
        .join("tmp")
        .join(filename)
}

fn map_materialized_detail_error(status_code: u16, detail: String) -> ApiError {
    ApiError {
        status: StatusCode::from_u16(status_code).unwrap_or(StatusCode::BAD_REQUEST),
        detail,
    }
}

fn import_invalid_archive_error() -> ApiError {
    let detail = materialize_import_invalid_archive_detail();
    map_materialized_detail_error(detail.status_code, detail.detail)
}

fn import_archive_too_large_error() -> ApiError {
    let detail = materialize_import_archive_too_large_detail();
    map_materialized_detail_error(detail.status_code, detail.detail)
}

fn validate_public_import_filename(filename: &str) -> Result<(), ApiError> {
    if filename.is_empty() || !(filename.ends_with(".tar.gz") || filename.ends_with(".tgz")) {
        return Err(import_invalid_archive_error());
    }
    Ok(())
}

async fn parse_import_multipart(mut request: Request) -> Result<Multipart, ApiError> {
    DefaultBodyLimit::max(import_upload_size_limit_bytes()?).apply(&mut request);
    Multipart::from_request(request, &())
        .await
        .map_err(|err| ApiError::bad_request(err.to_string()))
}

async fn write_import_upload_to_tmp(
    mut multipart: Multipart,
    tmp_path: &StdPath,
) -> Result<String, ApiError> {
    while let Some(mut field) = multipart
        .next_field()
        .await
        .map_err(|err| ApiError::bad_request(err.body_text()))?
    {
        if field.name() != Some("file") {
            continue;
        }

        let original_filename = field.file_name().unwrap_or("").to_string();
        validate_public_import_filename(&original_filename)?;
        let mut output = fs::File::create(tmp_path)
            .map_err(|_| ApiError::internal("Failed to create import temp file"))?;
        let mut total_size = 0_usize;
        while let Some(chunk) = field
            .chunk()
            .await
            .map_err(|err| ApiError::bad_request(err.body_text()))?
        {
            total_size = total_size
                .checked_add(chunk.len())
                .ok_or_else(|| ApiError::internal("Failed to read import upload"))?;
            if total_size > MAX_IMPORT_SIZE_BYTES {
                return Err(import_archive_too_large_error());
            }
            output
                .write_all(&chunk)
                .map_err(|_| ApiError::internal("Failed to write import temp file"))?;
        }
        return Ok(original_filename);
    }

    Err(ApiError::unprocessable("Field required"))
}

fn map_backup_job_status_lookup_error(err: AsyncJobBackupStatusLookupError) -> ApiError {
    match err {
        AsyncJobBackupStatusLookupError::NotFound => ApiError::not_found(
            async_job_backup_job_status_contracts()
                .not_found_error
                .detail,
        ),
        AsyncJobBackupStatusLookupError::Database(_) => {
            ApiError::internal("Failed to load backup job status")
        }
    }
}

fn map_export_history_lookup_error(_: ExportHistoryLookupError) -> ApiError {
    ApiError::internal("Failed to load export history")
}

fn map_backup_list_lookup_error(_: crate::BackupListLookupError) -> ApiError {
    ApiError::internal("Failed to load backup list")
}

fn map_candidate_write_error(err: CandidateWriteError, internal_detail: &'static str) -> ApiError {
    match err {
        CandidateWriteError::OwnershipGate(detail) | CandidateWriteError::Conflict(detail) => {
            ApiError::conflict(detail)
        }
        CandidateWriteError::NotFound(detail) => ApiError::not_found(detail),
        CandidateWriteError::InvalidInput(detail) => ApiError::unprocessable(detail),
        CandidateWriteError::MissingConfig(detail) => {
            ApiError::internal(format!("candidate write configuration missing: {detail}"))
        }
        CandidateWriteError::Database(_)
        | CandidateWriteError::Redis(_)
        | CandidateWriteError::Serialization(_)
        | CandidateWriteError::EmbeddingRuntime(_)
        | CandidateWriteError::TextRuntime(_)
        | CandidateWriteError::TableFillApplyRuntime(_)
        | CandidateWriteError::TableFillEmbeddingRuntime(_)
        | CandidateWriteError::ArchiveIo(_)
        | CandidateWriteError::ArchivePath(_) => ApiError::internal(internal_detail),
    }
}

pub async fn trigger_export(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ExportStartResponseContract>, ApiError> {
    let service = candidate_write_service(&state)?;
    let response = service
        .start_export_runtime(&CandidateExportStartRequest { user_id: user.id })
        .await
        .map_err(|err| map_candidate_write_error(err, "Failed to start export job"))?;
    Ok(Json(materialize_export_start_response(&response.job_id)))
}

#[derive(Debug, Deserialize)]
pub struct BackupStartPublicRequest {
    pub target_date: String,
}

#[derive(Debug, Deserialize)]
pub struct RestoreStartPublicRequest {
    pub filename: String,
}

fn default_import_mode() -> String {
    "replace".to_string()
}

#[derive(Debug, Deserialize)]
pub struct ImportPublicQuery {
    #[serde(default = "default_import_mode")]
    pub mode: String,
}

pub async fn trigger_backup(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<BackupStartPublicRequest>,
) -> Result<Json<crate::BackupStartResponseContract>, ApiError> {
    let service = candidate_write_service(&state)?;
    let response = service
        .start_backup_runtime(&crate::CandidateBackupStartRequest {
            user_id: user.id,
            target_date: body.target_date,
        })
        .await
        .map_err(|err| map_candidate_write_error(err, "Failed to start backup job"))?;
    Ok(Json(crate::materialize_backup_start_response(
        &response.job_id,
        &response.target_date,
    )))
}

pub async fn trigger_restore(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<RestoreStartPublicRequest>,
) -> Result<Json<RestoreStartResponseContract>, ApiError> {
    if !is_restore_archive_filename(&body.filename) {
        return Err(ApiError::unprocessable(
            RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR,
        ));
    }

    let list_service = backup_list_lookup_service(&state)?;
    let backups = list_service
        .load_backup_list(&BackupListLookupRequest { user_id: user.id })
        .await
        .map_err(map_backup_list_lookup_error)?;
    if !backups
        .iter()
        .any(|backup| backup.filename == body.filename)
    {
        let detail = materialize_restore_backup_not_found_detail();
        return Err(ApiError {
            status: StatusCode::from_u16(detail.status_code)
                .unwrap_or(StatusCode::INTERNAL_SERVER_ERROR),
            detail: detail.detail,
        });
    }

    let service = candidate_write_service(&state)?;
    let response = service
        .start_restore_runtime(&CandidateRestoreStartRequest {
            user_id: user.id,
            filename: body.filename,
        })
        .await
        .map_err(|err| map_candidate_write_error(err, "Failed to start restore job"))?;
    Ok(Json(materialize_restore_start_response(&response.job_id)))
}

pub async fn trigger_import(
    State(state): State<AppState>,
    Query(query): Query<ImportPublicQuery>,
    user: AuthUser,
    request: Request,
) -> Result<Json<ImportSuccessResponseContract>, ApiError> {
    if query.mode != "replace" {
        return Err(ApiError::unprocessable("import mode must be replace"));
    }

    let multipart = parse_import_multipart(request).await?;
    let tmp_filename = import_tmp_filename(user.id);
    let tmp_path = import_tmp_path(&state, &tmp_filename);
    let tmp_dir = tmp_path
        .parent()
        .ok_or_else(|| ApiError::internal("Failed to resolve import temp directory"))?;
    fs::create_dir_all(tmp_dir)
        .map_err(|_| ApiError::internal("Failed to create import temp directory"))?;

    let result = async {
        let original_filename = write_import_upload_to_tmp(multipart, &tmp_path).await?;
        let service = candidate_write_service(&state)?;
        let response = service
            .execute_import_upload(
                &CandidateImportExecuteRequest {
                    user_id: user.id,
                    tmp_filename: tmp_filename.clone(),
                    original_filename,
                    mode: query.mode.clone(),
                },
                &state.storage_path,
            )
            .await
            .map_err(|err| map_candidate_write_error(err, "Failed to import data"))?;

        if response.status != "ok" {
            return Err(ApiError::internal(
                response
                    .error
                    .unwrap_or_else(|| "Import failed".to_string()),
            ));
        }

        Ok(Json(materialize_import_success_response(
            &response.job_id,
            response.message.as_deref().unwrap_or("Import completed"),
            (!response.warnings.is_empty()).then_some(response.warnings),
        )))
    }
    .await;

    let _ = fs::remove_file(&tmp_path);
    result
}

fn export_archive_path(state: &AppState, user_id: Uuid, job_id: Uuid) -> std::path::PathBuf {
    std::path::PathBuf::from(&state.storage_path)
        .join("exports")
        .join(user_id.to_string())
        .join(format!("{job_id}.tar.gz"))
}

fn export_archive_dir_is_real_no_follow(path: &StdPath) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_dir())
}

fn export_archive_parents_are_real_no_follow(storage_root: &StdPath, user_id: Uuid) -> bool {
    if !export_archive_dir_is_real_no_follow(storage_root) {
        return false;
    }
    let exports_dir = storage_root.join("exports");
    if !export_archive_dir_is_real_no_follow(&exports_dir) {
        return false;
    }
    let user_export_dir = exports_dir.join(user_id.to_string());
    export_archive_dir_is_real_no_follow(&user_export_dir)
}

fn export_archive_is_regular_file_no_follow(
    storage_root: &StdPath,
    user_id: Uuid,
    path: &StdPath,
) -> bool {
    if !export_archive_parents_are_real_no_follow(storage_root, user_id) {
        return false;
    }
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())
}

fn map_export_download_not_ready_error(
    detail: ExportDownloadMaterializedDetailContract,
) -> ApiError {
    ApiError {
        status: StatusCode::from_u16(detail.status_code)
            .unwrap_or(StatusCode::INTERNAL_SERVER_ERROR),
        detail: detail.detail,
    }
}

fn map_export_download_missing_file_error(
    detail: ExportDownloadMissingFileMaterializedDetailContract,
) -> ApiError {
    ApiError {
        status: StatusCode::from_u16(detail.status_code)
            .unwrap_or(StatusCode::INTERNAL_SERVER_ERROR),
        detail: detail.detail,
    }
}

pub async fn download_export(
    Path(job_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Response, ApiError> {
    let service = backup_job_status_lookup_service(&state)?;
    let job = service
        .load_backup_job_status(&AsyncJobBackupStatusLookupRequest {
            user_id: user.id,
            job_id,
        })
        .await
        .map_err(map_backup_job_status_lookup_error)?;

    if job.job_type != "export" {
        return Err(ApiError::not_found(
            async_job_backup_job_status_contracts()
                .not_found_error
                .detail,
        ));
    }

    if job.status != "completed" {
        return Err(map_export_download_not_ready_error(
            materialize_export_download_not_ready_detail(&job.status),
        ));
    }

    let storage_root = StdPath::new(&state.storage_path);
    let file_path = export_archive_path(&state, user.id, job_id);
    if !export_archive_is_regular_file_no_follow(storage_root, user.id, &file_path) {
        return Err(map_export_download_missing_file_error(
            materialize_export_download_missing_file_detail(),
        ));
    }

    let filename = file_path
        .file_name()
        .and_then(|value| value.to_str())
        .ok_or_else(|| ApiError::internal("Failed to resolve export filename"))?
        .to_string();

    let response = ServeFile::new(&file_path)
        .oneshot(
            axum::http::Request::builder()
                .uri("/api/v1/data/export/download")
                .body(Body::empty())
                .expect("request"),
        )
        .await
        .map_err(|_| ApiError::internal("Failed to serve export file"))?;

    let (mut parts, body) = response.into_parts();
    parts.headers.insert(
        header::CONTENT_DISPOSITION,
        HeaderValue::from_str(&format!("attachment; filename=\"{filename}\""))
            .map_err(|_| ApiError::internal("Failed to build export filename header"))?,
    );
    Ok(Response::from_parts(parts, Body::new(body)))
}

pub async fn get_backup_list(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<BackupListResponseContract>, ApiError> {
    let service = backup_list_lookup_service(&state)?;
    let backups = service
        .load_backup_list(&BackupListLookupRequest { user_id: user.id })
        .await
        .map_err(map_backup_list_lookup_error)?;
    Ok(Json(materialize_backup_list_response(&backups)))
}

pub async fn get_export_history(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ExportHistoryResponseContract>, ApiError> {
    let service = export_history_lookup_service(&state)?;
    let exports = service
        .load_export_history(&ExportHistoryLookupRequest { user_id: user.id })
        .await
        .map_err(map_export_history_lookup_error)?;
    Ok(Json(materialize_export_history_response(&exports)))
}

pub async fn get_job_status(
    Path(job_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<AsyncJobBackupStatusResponseContract>, ApiError> {
    let service = backup_job_status_lookup_service(&state)?;
    let job = service
        .load_backup_job_status(&AsyncJobBackupStatusLookupRequest {
            user_id: user.id,
            job_id,
        })
        .await
        .map_err(map_backup_job_status_lookup_error)?;
    Ok(Json(materialize_async_job_backup_status(&job)))
}

#[cfg(test)]
mod tests {
    use std::{fs, sync::Arc};

    use async_trait::async_trait;
    use axum::{
        Json,
        body::{Body, to_bytes},
        extract::{Path, Query, State},
        http::{Request, StatusCode, header},
    };
    use chrono::Utc;
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        BackupStartPublicRequest, ImportPublicQuery, RestoreStartPublicRequest, download_export,
        get_backup_list, get_export_history, get_job_status, trigger_backup, trigger_export,
        trigger_import, trigger_restore,
    };
    use crate::app::AppState;
    use crate::candidate_write::{
        CandidateCleanupQuarantineRollbackDrillRequest,
        CandidateCleanupQuarantineRollbackDrillResponse, CandidateCleanupRetentionExecuteRequest,
        CandidateCleanupRetentionExecuteResponse, CandidateCleanupRetentionPreviewRequest,
        CandidateCleanupRetentionPreviewResponse, RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR,
    };
    use crate::public_api::middleware::AuthUser;
    use crate::{
        AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError,
        AsyncJobBackupStatusLookupPort, AsyncJobBackupStatusLookupRequest,
        AsyncJobExportHistoryLookupPort, BackupListFileContract, BackupListLookupError,
        BackupListLookupPort, BackupListLookupRequest,
        CandidateBackupRestoreVectorRebuildEnqueueRequest,
        CandidateBackupRestoreVectorRebuildEnqueueResponse, CandidateBackupStartRequest,
        CandidateBackupStartResponse, CandidateChatFinalizeRequest, CandidateChatFinalizeResponse,
        CandidateExportStartRequest, CandidateExportStartResponse, CandidateImportExecuteRequest,
        CandidateImportExecuteResponse, CandidateMemoryCompressionRequest,
        CandidateMemoryCompressionResponse, CandidateMemoryRebuildRuntimeCancelRequest,
        CandidateMemoryRebuildRuntimeCancelResponse, CandidateMemoryRebuildRuntimeStartRequest,
        CandidateMemoryRebuildRuntimeStartResponse, CandidateMemoryVectorStoreRequest,
        CandidateMemoryVectorStoreResponse, CandidateMemoryWritebackEmbedRequest,
        CandidateMemoryWritebackEmbedResponse, CandidateMemoryWritebackExecuteRequest,
        CandidateMemoryWritebackExecuteResponse, CandidateMemoryWritebackPrepareRequest,
        CandidateMemoryWritebackPrepareResponse, CandidateMemoryWritebackProgressRequest,
        CandidateMemoryWritebackProgressResponse, CandidateMemoryWritebackStatus,
        CandidateMessageCancelRequest, CandidateMessageCancelResponse,
        CandidateMessageContentRequest, CandidateMessageContentResponse,
        CandidateMessageStartRequest, CandidateMessageStartResponse, CandidateRestoreStartRequest,
        CandidateRestoreStartResponse, CandidateTextGenerateRequest, CandidateTextGenerateResponse,
        CandidateTokenLedgerEntry, CandidateWriteError, CandidateWritePort,
        ExportHistoryJobContract, ExportHistoryLookupError, ExportHistoryLookupRequest,
        MemoryTableFillApplyRuntimeRequest, MemoryTableFillApplyRuntimeResponse,
        MemoryTableFillEmbeddingRuntimeRequest, MemoryTableFillEmbeddingRuntimeResponse,
    };
    use blackbox_runtime_kernel::RuntimeMode;

    #[derive(Default)]
    struct StubBackupJobStatusLookupPort;

    #[derive(Default)]
    struct StubExportHistoryLookupPort;

    #[derive(Default)]
    struct StubBackupListLookupPort;

    #[derive(Default)]
    struct StubCandidateWritePort;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse"),
            email: "backup-public-read@example.com".to_string(),
            username: "backup-public-read".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[async_trait]
    impl AsyncJobBackupStatusLookupPort for StubBackupJobStatusLookupPort {
        async fn load_backup_job_status(
            &self,
            request: &AsyncJobBackupStatusLookupRequest,
        ) -> Result<AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError> {
            if request.job_id == Uuid::nil() {
                return Err(AsyncJobBackupStatusLookupError::NotFound);
            }

            if request.job_id
                == Uuid::parse_str("00000000-0000-0000-0000-000000000100")
                    .expect("uuid should parse")
            {
                return Ok(AsyncJobBackupStatusJobContract {
                    id: request.job_id.to_string(),
                    job_type: "export".to_string(),
                    status: "failed".to_string(),
                    result: json!({}),
                    error_message: Some("job failed".to_string()),
                    created_at: "2026-02-10T00:00:00Z".to_string(),
                    updated_at: "2026-02-10T00:00:00Z".to_string(),
                    export_file_exists: false,
                });
            }

            Ok(AsyncJobBackupStatusJobContract {
                id: request.job_id.to_string(),
                job_type: "export".to_string(),
                status: "completed".to_string(),
                result: json!({
                    "filename": format!("{}.tar.gz", request.job_id),
                    "size_bytes": 1024,
                }),
                error_message: None,
                created_at: "2026-02-09T00:00:00Z".to_string(),
                updated_at: "2026-02-09T00:00:00Z".to_string(),
                export_file_exists: true,
            })
        }
    }

    #[async_trait]
    impl AsyncJobExportHistoryLookupPort for StubExportHistoryLookupPort {
        async fn load_export_history(
            &self,
            request: &ExportHistoryLookupRequest,
        ) -> Result<Vec<ExportHistoryJobContract>, ExportHistoryLookupError> {
            if request.user_id == Uuid::nil() {
                return Ok(vec![]);
            }

            Ok(vec![
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000099".to_string(),
                    status: "running".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000099.tar.gz".to_string()),
                    size_bytes: Some(2048),
                    created_at: "2026-02-09T00:00:00Z".to_string(),
                    updated_at: "2026-02-09T00:00:00Z".to_string(),
                    error_message: None,
                    export_file_exists: false,
                },
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000101".to_string(),
                    status: "completed".to_string(),
                    filename: Some("00000000-0000-0000-0000-000000000101.tar.gz".to_string()),
                    size_bytes: Some(4096),
                    created_at: "2026-02-09T12:00:00Z".to_string(),
                    updated_at: "2026-02-09T12:05:00Z".to_string(),
                    error_message: None,
                    export_file_exists: true,
                },
                ExportHistoryJobContract {
                    job_id: "00000000-0000-0000-0000-000000000100".to_string(),
                    status: "failed".to_string(),
                    filename: None,
                    size_bytes: None,
                    created_at: "2026-02-10T00:00:00Z".to_string(),
                    updated_at: "2026-02-10T00:00:00Z".to_string(),
                    error_message: Some("traceback should stay private".to_string()),
                    export_file_exists: false,
                },
            ])
        }
    }

    #[async_trait]
    impl BackupListLookupPort for StubBackupListLookupPort {
        async fn load_backup_list(
            &self,
            request: &BackupListLookupRequest,
        ) -> Result<Vec<BackupListFileContract>, BackupListLookupError> {
            if request.user_id == Uuid::nil() {
                return Ok(vec![]);
            }

            Ok(vec![
                BackupListFileContract {
                    filename: "2026-02-08.tar.gz".to_string(),
                    size_bytes: 512,
                },
                BackupListFileContract {
                    filename: "2026-02-09.tar.gz".to_string(),
                    size_bytes: 2_097_152,
                },
            ])
        }
    }

    #[async_trait]
    impl CandidateWritePort for StubCandidateWritePort {
        async fn create_message_start(
            &self,
            _request: &CandidateMessageStartRequest,
        ) -> Result<CandidateMessageStartResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn finalize_chat_message(
            &self,
            _request: &CandidateChatFinalizeRequest,
        ) -> Result<CandidateChatFinalizeResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn persist_chat_message_content(
            &self,
            _request: &CandidateMessageContentRequest,
        ) -> Result<CandidateMessageContentResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn cancel_chat_message(
            &self,
            _request: &CandidateMessageCancelRequest,
        ) -> Result<CandidateMessageCancelResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn record_token_usage(
            &self,
            _plan: &blackbox_runtime_kernel::ChatStreamWritePlan,
        ) -> Result<CandidateTokenLedgerEntry, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn enqueue_memory_writeback(
            &self,
            _command: &blackbox_runtime_kernel::MemoryWritebackCommand,
            _message_id: Uuid,
        ) -> Result<CandidateMemoryWritebackStatus, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn prepare_memory_writeback(
            &self,
            _request: &CandidateMemoryWritebackPrepareRequest,
        ) -> Result<CandidateMemoryWritebackPrepareResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn embed_memory_writeback_texts(
            &self,
            _request: &CandidateMemoryWritebackEmbedRequest,
        ) -> Result<CandidateMemoryWritebackEmbedResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn generate_text(
            &self,
            _request: &CandidateTextGenerateRequest,
        ) -> Result<CandidateTextGenerateResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn store_memory_vector_records(
            &self,
            _request: &CandidateMemoryVectorStoreRequest,
        ) -> Result<CandidateMemoryVectorStoreResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn write_memory_writeback_progress(
            &self,
            _request: &CandidateMemoryWritebackProgressRequest,
        ) -> Result<CandidateMemoryWritebackProgressResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn compress_memory_tables(
            &self,
            _request: &CandidateMemoryCompressionRequest,
        ) -> Result<CandidateMemoryCompressionResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn execute_memory_writeback(
            &self,
            _request: &CandidateMemoryWritebackExecuteRequest,
        ) -> Result<CandidateMemoryWritebackExecuteResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn apply_memory_table_fill(
            &self,
            _request: &MemoryTableFillApplyRuntimeRequest,
        ) -> Result<MemoryTableFillApplyRuntimeResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn apply_memory_table_fill_embedding(
            &self,
            _request: &MemoryTableFillEmbeddingRuntimeRequest,
        ) -> Result<MemoryTableFillEmbeddingRuntimeResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn start_memory_rebuild_runtime(
            &self,
            _request: &CandidateMemoryRebuildRuntimeStartRequest,
        ) -> Result<CandidateMemoryRebuildRuntimeStartResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn cancel_memory_rebuild_runtime(
            &self,
            _request: &CandidateMemoryRebuildRuntimeCancelRequest,
        ) -> Result<CandidateMemoryRebuildRuntimeCancelResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn enqueue_backup_restore_vector_rebuilds(
            &self,
            _request: &CandidateBackupRestoreVectorRebuildEnqueueRequest,
        ) -> Result<CandidateBackupRestoreVectorRebuildEnqueueResponse, CandidateWriteError>
        {
            unreachable!("not used in backup public api tests")
        }

        async fn start_backup_runtime(
            &self,
            request: &CandidateBackupStartRequest,
        ) -> Result<CandidateBackupStartResponse, CandidateWriteError> {
            Ok(CandidateBackupStartResponse {
                job_id: "00000000-0000-0000-0000-000000000322".to_string(),
                status: "pending".to_string(),
                target_date: request.target_date.clone(),
            })
        }

        async fn start_export_runtime(
            &self,
            request: &CandidateExportStartRequest,
        ) -> Result<CandidateExportStartResponse, CandidateWriteError> {
            Ok(CandidateExportStartResponse {
                job_id: if request.user_id == Uuid::nil() {
                    "00000000-0000-0000-0000-000000000000".to_string()
                } else {
                    "00000000-0000-0000-0000-000000000321".to_string()
                },
                status: "pending".to_string(),
                message: "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
                    .to_string(),
            })
        }

        async fn start_restore_runtime(
            &self,
            request: &CandidateRestoreStartRequest,
        ) -> Result<CandidateRestoreStartResponse, CandidateWriteError> {
            Ok(CandidateRestoreStartResponse {
                job_id: if request.filename == "missing.tar.gz" {
                    "00000000-0000-0000-0000-000000000000".to_string()
                } else {
                    "00000000-0000-0000-0000-000000000323".to_string()
                },
                status: "pending".to_string(),
                message: "Restore job started. Your data will be read-only during restore."
                    .to_string(),
            })
        }

        async fn execute_import_upload(
            &self,
            _request: &CandidateImportExecuteRequest,
            _storage_path: &str,
        ) -> Result<CandidateImportExecuteResponse, CandidateWriteError> {
            Ok(CandidateImportExecuteResponse {
                job_id: "00000000-0000-0000-0000-000000000324".to_string(),
                status: "ok".to_string(),
                message: Some("Import (replace) completed".to_string()),
                queued_rebuild_jobs: vec![],
                warnings: vec![],
                error: None,
            })
        }

        async fn preview_cleanup_retention(
            &self,
            _request: &CandidateCleanupRetentionPreviewRequest,
            _storage_path: &str,
        ) -> Result<CandidateCleanupRetentionPreviewResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn execute_cleanup_retention(
            &self,
            _request: &CandidateCleanupRetentionExecuteRequest,
            _storage_path: &str,
        ) -> Result<CandidateCleanupRetentionExecuteResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }

        async fn drill_cleanup_quarantine_rollback(
            &self,
            _request: &CandidateCleanupQuarantineRollbackDrillRequest,
            _storage_path: &str,
        ) -> Result<CandidateCleanupQuarantineRollbackDrillResponse, CandidateWriteError> {
            unreachable!("not used in backup public api tests")
        }
    }

    fn state_with_backup_public_read_ports() -> AppState {
        let mut state = AppState::test_stub(RuntimeMode::ReadOnlyParity);
        state.backup_job_status_lookup = Some(Arc::new(StubBackupJobStatusLookupPort));
        state.export_history_lookup = Some(Arc::new(StubExportHistoryLookupPort));
        state.backup_list_lookup = Some(Arc::new(StubBackupListLookupPort));
        state
    }

    fn state_with_export_start_port() -> AppState {
        let mut state = AppState::test_stub(RuntimeMode::CandidateWrite);
        state.candidate_write = Some(Arc::new(StubCandidateWritePort));
        state
    }

    fn state_with_backup_start_port() -> AppState {
        let mut state = AppState::test_stub(RuntimeMode::CandidateWrite);
        state.candidate_write = Some(Arc::new(StubCandidateWritePort));
        state
    }

    fn state_with_restore_start_port() -> AppState {
        let mut state = state_with_backup_start_port();
        state.backup_list_lookup = Some(Arc::new(StubBackupListLookupPort));
        state
    }

    fn state_with_import_port(storage_path: &str) -> AppState {
        let mut state = AppState::test_stub(RuntimeMode::CandidateWrite);
        state.storage_path = storage_path.to_string();
        state.candidate_write = Some(Arc::new(StubCandidateWritePort));
        state
    }

    fn state_with_storage_path(storage_path: &str) -> AppState {
        let mut state = state_with_backup_public_read_ports();
        state.storage_path = storage_path.to_string();
        state
    }

    fn multipart_request(filename: &str, content: &[u8]) -> Request<Body> {
        let boundary = "blackbox-import-boundary";
        let mut body = Vec::new();
        body.extend_from_slice(format!("--{boundary}\r\n").as_bytes());
        body.extend_from_slice(
            format!("Content-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n")
                .as_bytes(),
        );
        body.extend_from_slice(b"Content-Type: application/gzip\r\n\r\n");
        body.extend_from_slice(content);
        body.extend_from_slice(format!("\r\n--{boundary}--\r\n").as_bytes());

        Request::builder()
            .method("POST")
            .uri("/api/v1/data/import")
            .header(
                header::CONTENT_TYPE,
                format!("multipart/form-data; boundary={boundary}"),
            )
            .body(Body::from(body))
            .expect("request should build")
    }

    #[tokio::test]
    async fn public_backup_list_handler_materializes_python_public_shape() {
        let state = state_with_backup_public_read_ports();

        let Json(body) = get_backup_list(State(state), sample_user())
            .await
            .expect("backup list should load");

        assert_eq!(
            serde_json::to_value(body).expect("body should serialize"),
            json!({
                "backups": [
                    {
                        "filename": "2026-02-09.tar.gz",
                        "date": "2026-02-09",
                        "size_bytes": 2097152,
                        "size_human": "2.0 MB"
                    },
                    {
                        "filename": "2026-02-08.tar.gz",
                        "date": "2026-02-08",
                        "size_bytes": 512,
                        "size_human": "512 B"
                    }
                ]
            })
        );
    }

    #[tokio::test]
    async fn public_export_history_handler_materializes_sanitized_public_shape() {
        let state = state_with_backup_public_read_ports();

        let Json(body) = get_export_history(State(state), sample_user())
            .await
            .expect("export history should load");

        assert_eq!(
            serde_json::to_value(body).expect("body should serialize"),
            json!({
                "exports": [
                    {
                        "job_id": "00000000-0000-0000-0000-000000000099",
                        "status": "running",
                        "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                        "size_bytes": 2048,
                        "created_at": "2026-02-09T00:00:00Z",
                        "updated_at": "2026-02-09T00:00:00Z",
                        "error_message": serde_json::Value::Null,
                        "download_ready": false
                    },
                    {
                        "job_id": "00000000-0000-0000-0000-000000000101",
                        "status": "completed",
                        "filename": "00000000-0000-0000-0000-000000000101.tar.gz",
                        "size_bytes": 4096,
                        "created_at": "2026-02-09T12:00:00Z",
                        "updated_at": "2026-02-09T12:05:00Z",
                        "error_message": serde_json::Value::Null,
                        "download_ready": true
                    },
                    {
                        "job_id": "00000000-0000-0000-0000-000000000100",
                        "status": "failed",
                        "filename": serde_json::Value::Null,
                        "size_bytes": serde_json::Value::Null,
                        "created_at": "2026-02-10T00:00:00Z",
                        "updated_at": "2026-02-10T00:00:00Z",
                        "error_message": "Export failed. Please try again. If the problem persists, contact support.",
                        "download_ready": false
                    }
                ]
            })
        );
    }

    #[tokio::test]
    async fn public_backup_job_status_handler_returns_public_contract() {
        let state = state_with_backup_public_read_ports();
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000099").expect("uuid should parse");

        let Json(body) = get_job_status(Path(job_id), State(state), sample_user())
            .await
            .expect("job status should load");

        assert_eq!(
            serde_json::to_value(body).expect("body should serialize"),
            json!({
                "id": "00000000-0000-0000-0000-000000000099",
                "job_type": "export",
                "status": "completed",
                "result": {
                    "filename": "00000000-0000-0000-0000-000000000099.tar.gz",
                    "size_bytes": 1024,
                    "download_ready": true
                },
                "error_message": serde_json::Value::Null,
                "created_at": "2026-02-09T00:00:00Z",
                "updated_at": "2026-02-09T00:00:00Z"
            })
        );
    }

    #[tokio::test]
    async fn public_backup_job_status_handler_maps_not_found_to_public_detail() {
        let state = state_with_backup_public_read_ports();
        let err = get_job_status(Path(Uuid::nil()), State(state), sample_user())
            .await
            .expect_err("missing job should map to not found");

        assert_eq!(err.status, axum::http::StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Async Job not found");
    }

    #[tokio::test]
    async fn public_export_trigger_handler_materializes_public_contract() {
        let Json(body) = trigger_export(State(state_with_export_start_port()), sample_user())
            .await
            .expect("export trigger should start");

        assert_eq!(
            serde_json::to_value(body).expect("body should serialize"),
            json!({
                "job_id": "00000000-0000-0000-0000-000000000321",
                "status": "pending",
                "message": "Export job started. Check status with GET /api/v1/data/jobs/{job_id}."
            })
        );
    }

    #[tokio::test]
    async fn public_backup_trigger_handler_materializes_public_contract() {
        let Json(body) = trigger_backup(
            State(state_with_backup_start_port()),
            sample_user(),
            Json(BackupStartPublicRequest {
                target_date: "2026-04-15".to_string(),
            }),
        )
        .await
        .expect("backup trigger should start");

        assert_eq!(
            serde_json::to_value(body).expect("body should serialize"),
            json!({
                "job_id": "00000000-0000-0000-0000-000000000322",
                "status": "pending",
                "message": "Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.",
                "target_date": "2026-04-15",
            })
        );
    }

    #[tokio::test]
    async fn public_restore_trigger_handler_materializes_public_contract() {
        let Json(body) = trigger_restore(
            State(state_with_restore_start_port()),
            sample_user(),
            Json(RestoreStartPublicRequest {
                filename: "2026-02-09.tar.gz".to_string(),
            }),
        )
        .await
        .expect("restore trigger should start");

        assert_eq!(
            serde_json::to_value(body).expect("body should serialize"),
            json!({
                "job_id": "00000000-0000-0000-0000-000000000323",
                "status": "pending",
                "message": "Restore job started. Your data will be read-only during restore.",
                "warnings": serde_json::Value::Null,
            })
        );
    }

    #[tokio::test]
    async fn public_import_trigger_handler_materializes_public_contract_and_cleans_tmp() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-public-import-{}", Uuid::new_v4()));
        let state = state_with_import_port(storage_root.to_str().expect("utf8 path"));

        let Json(body) = trigger_import(
            State(state),
            Query(ImportPublicQuery {
                mode: "replace".to_string(),
            }),
            sample_user(),
            multipart_request("incoming.tgz", b"archive bytes"),
        )
        .await
        .expect("import should complete");

        assert_eq!(
            serde_json::to_value(body).expect("body should serialize"),
            json!({
                "job_id": "00000000-0000-0000-0000-000000000324",
                "status": "completed",
                "message": "Import (replace) completed",
                "warnings": serde_json::Value::Null,
            })
        );
        let tmp_dir = storage_root.join("tmp");
        let tmp_entries = fs::read_dir(&tmp_dir)
            .map(|entries| entries.count())
            .unwrap_or_default();
        assert_eq!(tmp_entries, 0, "import temp file should be removed");
        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn public_import_trigger_handler_rejects_invalid_archive_filename() {
        let storage_root =
            std::env::temp_dir().join(format!("blackbox-public-import-invalid-{}", Uuid::new_v4()));
        let state = state_with_import_port(storage_root.to_str().expect("utf8 path"));

        let err = trigger_import(
            State(state),
            Query(ImportPublicQuery {
                mode: "replace".to_string(),
            }),
            sample_user(),
            multipart_request("incoming.zip", b"archive bytes"),
        )
        .await
        .expect_err("invalid import archive should fail");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "File must be a .tar.gz archive");
        let _ = fs::remove_dir_all(storage_root);
    }

    #[tokio::test]
    async fn public_restore_trigger_handler_maps_missing_backup_to_contract() {
        let err = trigger_restore(
            State(state_with_restore_start_port()),
            sample_user(),
            Json(RestoreStartPublicRequest {
                filename: "missing.tar.gz".to_string(),
            }),
        )
        .await
        .expect_err("missing backup should fail");

        assert_eq!(err.status, StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Backup not found");
    }

    #[tokio::test]
    async fn public_restore_trigger_handler_rejects_invalid_filename_before_lookup_services() {
        for filename in [
            "",
            "2026-02-09.zip",
            "../2026-02-09.tar.gz",
            "nested/2026-02-09.tar.gz",
            "nested\\2026-02-09.tar.gz",
            " 2026-02-09.tar.gz",
            "2026-02-09.tar.gz ",
        ] {
            let err = trigger_restore(
                State(AppState::test_stub(RuntimeMode::CandidateWrite)),
                sample_user(),
                Json(RestoreStartPublicRequest {
                    filename: filename.to_string(),
                }),
            )
            .await
            .expect_err("invalid restore filename should fail before services are required");

            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
            assert_eq!(err.detail, RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR);
        }
    }

    #[tokio::test]
    async fn public_export_download_handler_serves_export_archive() {
        let temp_dir = std::env::temp_dir().join(format!("blackbox-export-{}", Uuid::new_v4()));
        let user = sample_user();
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000099").expect("uuid should parse");
        let export_dir = temp_dir.join("exports").join(user.id.to_string());
        std::fs::create_dir_all(&export_dir).expect("export dir should exist");
        let archive_path = export_dir.join(format!("{job_id}.tar.gz"));
        std::fs::write(&archive_path, b"archive-bytes").expect("archive should be written");

        let response = download_export(
            Path(job_id),
            State(state_with_storage_path(
                temp_dir.to_str().expect("utf8 path"),
            )),
            user,
        )
        .await
        .expect("download should succeed");

        assert_eq!(response.status(), StatusCode::OK);
        assert_eq!(
            response
                .headers()
                .get(header::CONTENT_TYPE)
                .and_then(|value| value.to_str().ok()),
            Some("application/gzip")
        );
        assert_eq!(
            response
                .headers()
                .get(header::CONTENT_DISPOSITION)
                .and_then(|value| value.to_str().ok()),
            Some("attachment; filename=\"00000000-0000-0000-0000-000000000099.tar.gz\"")
        );
        let body = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        assert_eq!(body.as_ref(), b"archive-bytes");

        let _ = std::fs::remove_dir_all(temp_dir);
    }

    #[tokio::test]
    async fn public_export_download_handler_maps_missing_file_to_contract() {
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000099").expect("uuid should parse");
        let err = download_export(
            Path(job_id),
            State(state_with_storage_path(
                "/tmp/nonexistent-blackbox-export-storage",
            )),
            sample_user(),
        )
        .await
        .expect_err("missing file should fail");

        assert_eq!(err.status, StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Export file not found on disk");
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn public_export_download_handler_rejects_symlinked_archive_leaf() {
        let temp_dir =
            std::env::temp_dir().join(format!("blackbox-export-symlink-{}", Uuid::new_v4()));
        let outside_dir =
            std::env::temp_dir().join(format!("blackbox-export-symlink-target-{}", Uuid::new_v4()));
        let user = sample_user();
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000099").expect("uuid should parse");
        let export_dir = temp_dir.join("exports").join(user.id.to_string());
        std::fs::create_dir_all(&export_dir).expect("export dir should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_archive = outside_dir.join("outside.tar.gz");
        std::fs::write(&outside_archive, b"outside-archive")
            .expect("outside archive should be written");
        let archive_path = export_dir.join(format!("{job_id}.tar.gz"));
        std::os::unix::fs::symlink(&outside_archive, &archive_path)
            .expect("archive symlink should be creatable");

        let err = download_export(
            Path(job_id),
            State(state_with_storage_path(
                temp_dir.to_str().expect("utf8 path"),
            )),
            user,
        )
        .await
        .expect_err("symlinked archive leaf should not be served");

        assert_eq!(err.status, StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Export file not found on disk");
        assert!(
            std::fs::symlink_metadata(&archive_path)
                .expect("symlink metadata should remain")
                .file_type()
                .is_symlink(),
            "download guard must not replace or follow symlinked export leaves"
        );
        assert!(outside_archive.exists());

        let _ = std::fs::remove_dir_all(temp_dir);
        let _ = std::fs::remove_dir_all(outside_dir);
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn public_export_download_handler_rejects_symlinked_export_parent() {
        let temp_dir =
            std::env::temp_dir().join(format!("blackbox-export-parent-symlink-{}", Uuid::new_v4()));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-export-parent-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user = sample_user();
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000099").expect("uuid should parse");
        let outside_export_dir = outside_dir.join(user.id.to_string());
        std::fs::create_dir_all(&temp_dir).expect("storage root should exist");
        std::fs::create_dir_all(&outside_export_dir).expect("outside export dir should exist");
        let outside_archive = outside_export_dir.join(format!("{job_id}.tar.gz"));
        std::fs::write(&outside_archive, b"outside-archive")
            .expect("outside archive should be written");
        let exports_parent = temp_dir.join("exports");
        std::os::unix::fs::symlink(&outside_dir, &exports_parent)
            .expect("exports parent symlink should be creatable");

        let err = download_export(
            Path(job_id),
            State(state_with_storage_path(
                temp_dir.to_str().expect("utf8 path"),
            )),
            user,
        )
        .await
        .expect_err("symlinked export parent should not be served");

        assert_eq!(err.status, StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Export file not found on disk");
        assert!(
            std::fs::symlink_metadata(&exports_parent)
                .expect("exports parent symlink should remain")
                .file_type()
                .is_symlink(),
            "download guard must not replace or follow symlinked export parents"
        );
        assert!(outside_archive.exists());

        let _ = std::fs::remove_dir_all(temp_dir);
        let _ = std::fs::remove_dir_all(outside_dir);
    }

    #[tokio::test]
    #[cfg(unix)]
    async fn public_export_download_handler_rejects_symlinked_user_export_dir() {
        let temp_dir = std::env::temp_dir().join(format!(
            "blackbox-export-user-dir-symlink-{}",
            Uuid::new_v4()
        ));
        let outside_dir = std::env::temp_dir().join(format!(
            "blackbox-export-user-dir-symlink-target-{}",
            Uuid::new_v4()
        ));
        let user = sample_user();
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000099").expect("uuid should parse");
        let export_parent = temp_dir.join("exports");
        let user_export_dir = export_parent.join(user.id.to_string());
        std::fs::create_dir_all(&export_parent).expect("export parent should exist");
        std::fs::create_dir_all(&outside_dir).expect("outside dir should exist");
        let outside_archive = outside_dir.join(format!("{job_id}.tar.gz"));
        std::fs::write(&outside_archive, b"outside-archive")
            .expect("outside archive should be written");
        std::os::unix::fs::symlink(&outside_dir, &user_export_dir)
            .expect("user export dir symlink should be creatable");

        let err = download_export(
            Path(job_id),
            State(state_with_storage_path(
                temp_dir.to_str().expect("utf8 path"),
            )),
            user,
        )
        .await
        .expect_err("symlinked user export dir should not be served");

        assert_eq!(err.status, StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Export file not found on disk");
        assert!(
            std::fs::symlink_metadata(&user_export_dir)
                .expect("user export dir symlink should remain")
                .file_type()
                .is_symlink(),
            "download guard must not replace or follow symlinked user export dirs"
        );
        assert!(outside_archive.exists());

        let _ = std::fs::remove_dir_all(temp_dir);
        let _ = std::fs::remove_dir_all(outside_dir);
    }

    #[tokio::test]
    async fn public_export_download_handler_maps_not_ready_status_to_contract() {
        let err = download_export(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000100").expect("uuid should parse"),
            ),
            State(state_with_backup_public_read_ports()),
            sample_user(),
        )
        .await
        .expect_err("non-completed export should fail");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Export not ready, status: failed");
    }

    #[tokio::test]
    async fn public_export_trigger_handler_requires_candidate_write_service() {
        let err = trigger_export(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("missing service should fail");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "candidate write service is not configured");
    }

    #[tokio::test]
    async fn public_backup_trigger_handler_requires_candidate_write_service() {
        let err = trigger_backup(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(BackupStartPublicRequest {
                target_date: "2026-04-15".to_string(),
            }),
        )
        .await
        .expect_err("missing service should fail");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "candidate write service is not configured");
    }

    #[tokio::test]
    async fn public_backup_list_handler_requires_configured_service() {
        let err = get_backup_list(
            State(AppState::test_stub(RuntimeMode::ReadOnlyParity)),
            sample_user(),
        )
        .await
        .expect_err("missing service should fail");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "backup list lookup service is not configured");
    }
}
