use std::sync::Arc;

use axum::{
    Json,
    body::Body,
    extract::{DefaultBodyLimit, FromRequest, Multipart, Path, Query, Request, State},
    http::{HeaderMap, HeaderValue, Method, StatusCode, header},
    response::Response,
};
use serde::Deserialize;
use tower::ServiceExt;
use tower_http::services::ServeFile;
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::app::AppState;
use crate::backend_runtime::{
    RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR, is_restore_archive_filename,
};
use crate::filesystem_storage::{FilesystemStoragePort, LocalFilesystemStorage};
use crate::{
    AsyncJobBackupStatusLookupError, AsyncJobBackupStatusLookupPort,
    AsyncJobBackupStatusLookupRequest, AsyncJobBackupStatusResponseContract,
    AsyncJobExportHistoryLookupPort, BackendExportStartRequest, BackendImportExecuteRequest,
    BackendRestoreStartRequest, BackendRuntimeError, BackendRuntimePort, BackupListLookupPort,
    BackupListLookupRequest, BackupListResponseContract, BackupStartResponseContract,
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

fn backend_runtime_service(state: &AppState) -> Result<Arc<dyn BackendRuntimePort>, ApiError> {
    state
        .backend_runtime
        .clone()
        .ok_or_else(|| ApiError::internal("backend runtime service is not configured"))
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

fn import_tmp_key(filename: &str) -> String {
    format!("tmp/{filename}")
}

fn map_materialized_detail_error(status_code: u16, detail: String) -> ApiError {
    ApiError {
        status: StatusCode::from_u16(status_code).unwrap_or(StatusCode::BAD_REQUEST),
        detail,
        code: None,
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
    storage: &dyn FilesystemStoragePort,
    storage_key: &str,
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
        let mut output = storage
            .begin_write(storage_key)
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
                .write_chunk(&chunk)
                .map_err(|_| ApiError::internal("Failed to write import temp file"))?;
        }
        output
            .commit()
            .map_err(|_| ApiError::internal("Failed to commit import temp file"))?;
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

fn map_backend_runtime_error(err: BackendRuntimeError, internal_detail: &'static str) -> ApiError {
    match err {
        BackendRuntimeError::Conflict(detail) => ApiError::conflict(detail),
        BackendRuntimeError::NotFound(detail) => ApiError::not_found(detail),
        BackendRuntimeError::InvalidInput(detail) => ApiError::unprocessable(detail),
        BackendRuntimeError::MissingConfig(detail) => {
            ApiError::internal(format!("backend runtime configuration missing: {detail}"))
        }
        BackendRuntimeError::Database(_)
        | BackendRuntimeError::Redis(_)
        | BackendRuntimeError::Serialization(_)
        | BackendRuntimeError::TextRuntime(_)
        | BackendRuntimeError::ArchiveIo(_)
        | BackendRuntimeError::ArchivePath(_)
        | BackendRuntimeError::Hindsight(_)
        | BackendRuntimeError::Worker(_) => ApiError::internal(internal_detail),
    }
}

#[utoipa::path(
    post,
    path = "/api/v1/data/export",
    tag = "data",
    responses(
        (status = 200, description = "Export job started asynchronously; poll GET /api/v1/data/jobs/{job_id} until status is completed, then download via GET /api/v1/data/export/{job_id}/download", body = ExportStartResponseContract),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 409, description = "An export job is already running", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn trigger_export(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ExportStartResponseContract>, ApiError> {
    let service = backend_runtime_service(&state)?;
    let response = service
        .start_export_runtime(&BackendExportStartRequest { user_id: user.id })
        .await
        .map_err(|err| map_backend_runtime_error(err, "Failed to start export job"))?;
    Ok(Json(materialize_export_start_response(&response.job_id)))
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct BackupStartPublicRequest {
    pub target_date: String,
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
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

/// Multipart form payload for [`trigger_import`]: a single `file` part
/// carrying a `.tar.gz` / `.tgz` export archive.
#[derive(Debug, utoipa::ToSchema)]
pub struct ImportUploadForm {
    #[schema(format = Binary)]
    #[allow(dead_code)]
    file: String,
}

#[utoipa::path(
    post,
    path = "/api/v1/data/backup",
    tag = "data",
    request_body = BackupStartPublicRequest,
    responses(
        (status = 200, description = "Backup job started asynchronously for the target date; poll GET /api/v1/data/jobs/{job_id}", body = BackupStartResponseContract),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 409, description = "A backup job is already running", body = ErrorBody),
        (status = 422, description = "Invalid target_date", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn trigger_backup(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<BackupStartPublicRequest>,
) -> Result<Json<crate::BackupStartResponseContract>, ApiError> {
    let service = backend_runtime_service(&state)?;
    let response = service
        .start_backup_runtime(&crate::BackendBackupStartRequest {
            user_id: user.id,
            target_date: body.target_date,
        })
        .await
        .map_err(|err| map_backend_runtime_error(err, "Failed to start backup job"))?;
    Ok(Json(crate::materialize_backup_start_response(
        &response.job_id,
        &response.target_date,
    )))
}

#[utoipa::path(
    post,
    path = "/api/v1/data/restore",
    tag = "data",
    request_body = RestoreStartPublicRequest,
    responses(
        (status = 200, description = "Restore job started asynchronously. Destructive: replaces the user's current data from the named backup archive; data is read-only during restore. Poll GET /api/v1/data/jobs/{job_id}", body = RestoreStartResponseContract),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Backup archive not found", body = ErrorBody),
        (status = 409, description = "A restore job is already running", body = ErrorBody),
        (status = 422, description = "Invalid archive filename", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
            code: None,
        });
    }

    let service = backend_runtime_service(&state)?;
    let response = service
        .start_restore_runtime(&BackendRestoreStartRequest {
            user_id: user.id,
            filename: body.filename,
        })
        .await
        .map_err(|err| map_backend_runtime_error(err, "Failed to start restore job"))?;
    Ok(Json(materialize_restore_start_response(&response.job_id)))
}

#[utoipa::path(
    post,
    path = "/api/v1/data/import",
    tag = "data",
    params(
        ("mode" = Option<String>, Query, description = "Import mode; only \"replace\" (the default) is supported"),
    ),
    request_body(content = ImportUploadForm, content_type = "multipart/form-data"),
    responses(
        (status = 200, description = "Import executed synchronously. Destructive: replace mode overwrites the user's current data with the uploaded archive", body = ImportSuccessResponseContract),
        (status = 400, description = "Malformed multipart body, invalid archive (must be .tar.gz/.tgz), or archive exceeds the 500 MB limit", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Missing file field or unsupported import mode", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
    let tmp_key = import_tmp_key(&tmp_filename);
    let storage = LocalFilesystemStorage::new(&state.storage_path);

    let result = async {
        let original_filename = write_import_upload_to_tmp(multipart, &storage, &tmp_key).await?;
        let service = backend_runtime_service(&state)?;
        let response = service
            .execute_import_upload(
                &BackendImportExecuteRequest {
                    user_id: user.id,
                    tmp_filename: tmp_filename.clone(),
                    original_filename,
                    mode: query.mode.clone(),
                },
                &state.storage_path,
            )
            .await
            .map_err(|err| map_backend_runtime_error(err, "Failed to import data"))?;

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

    let _ = storage.delete(&tmp_key);
    result
}

fn export_archive_key(user_id: Uuid, job_id: Uuid) -> String {
    format!("exports/{user_id}/{job_id}.tar.gz")
}

fn map_export_download_not_ready_error(
    detail: ExportDownloadMaterializedDetailContract,
) -> ApiError {
    ApiError {
        status: StatusCode::from_u16(detail.status_code)
            .unwrap_or(StatusCode::INTERNAL_SERVER_ERROR),
        detail: detail.detail,
        code: None,
    }
}

fn map_export_download_missing_file_error(
    detail: ExportDownloadMissingFileMaterializedDetailContract,
) -> ApiError {
    ApiError {
        status: StatusCode::from_u16(detail.status_code)
            .unwrap_or(StatusCode::INTERNAL_SERVER_ERROR),
        detail: detail.detail,
        code: None,
    }
}

#[utoipa::path(
    get,
    path = "/api/v1/data/export/{job_id}/download",
    tag = "data",
    params(("job_id" = Uuid, Path, description = "Export job id")),
    responses(
        (status = 200, description = "Export archive bytes; honors Range/conditional headers", content_type = "application/gzip"),
        (status = 206, description = "Partial content when the request carries a satisfiable `Range` header", content_type = "application/gzip"),
        (status = 400, description = "Export not ready (job not completed yet)", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Job not found, not an export job, or export file missing on disk", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn download_export(
    Path(job_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    method: Method,
    headers: HeaderMap,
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

    let storage = LocalFilesystemStorage::new(&state.storage_path);
    let storage_key = export_archive_key(user.id, job_id);
    let file_path =
        storage
            .resolve_read(&storage_key)
            .map_err(|_| {
                map_export_download_missing_file_error(
                    materialize_export_download_missing_file_detail(),
                )
            })?
            .ok_or_else(|| {
                map_export_download_missing_file_error(
                    materialize_export_download_missing_file_detail(),
                )
            })?;

    let filename = file_path
        .file_name()
        .and_then(|value| value.to_str())
        .ok_or_else(|| ApiError::internal("Failed to resolve export filename"))?
        .to_string();

    // Forward the client method and headers so ServeFile can honor
    // Range / conditional request semantics (206, 304, ...).
    let mut serve_request = axum::http::Request::builder()
        .method(method)
        .uri("/api/v1/data/export/download")
        .body(Body::empty())
        .expect("request");
    *serve_request.headers_mut() = headers;
    let response = ServeFile::new(&file_path)
        .oneshot(serve_request)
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

#[utoipa::path(
    get,
    path = "/api/v1/data/backups",
    tag = "data",
    responses(
        (status = 200, description = "Backup archives available for restore, newest first", body = BackupListResponseContract),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    get,
    path = "/api/v1/data/exports",
    tag = "data",
    responses(
        (status = 200, description = "Export job history; download_ready marks archives that can be downloaded", body = ExportHistoryResponseContract),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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

#[utoipa::path(
    get,
    path = "/api/v1/data/jobs/{job_id}",
    tag = "data",
    params(("job_id" = Uuid, Path, description = "Async job id (export, backup, or restore)")),
    responses(
        (status = 200, description = "Async job status; `result` is job-type-specific free-form metadata", body = AsyncJobBackupStatusResponseContract),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Async Job not found", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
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
        http::{HeaderMap, HeaderValue, Method, Request, StatusCode, header},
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
    use crate::backend_runtime::{
        BackendCleanupQuarantineRollbackDrillRequest,
        BackendCleanupQuarantineRollbackDrillResponse, BackendCleanupRetentionExecuteRequest,
        BackendCleanupRetentionExecuteResponse, BackendCleanupRetentionPreviewRequest,
        BackendCleanupRetentionPreviewResponse, RESTORE_ARCHIVE_FILENAME_BASENAME_ERROR,
    };
    use crate::public_api::middleware::AuthUser;
    use crate::{
        AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError,
        AsyncJobBackupStatusLookupPort, AsyncJobBackupStatusLookupRequest,
        AsyncJobExportHistoryLookupPort, BackendBackupStartRequest, BackendBackupStartResponse,
        BackendChatFinalizeRequest, BackendChatFinalizeResponse, BackendExportStartRequest,
        BackendExportStartResponse, BackendImportExecuteRequest, BackendImportExecuteResponse,
        BackendMessageCancelRequest, BackendMessageCancelResponse, BackendMessageContentRequest,
        BackendMessageContentResponse, BackendMessageStartRequest, BackendMessageStartResponse,
        BackendRestoreStartRequest, BackendRestoreStartResponse, BackendRuntimeError,
        BackendRuntimePort, BackendTextGenerateRequest, BackendTextGenerateResponse,
        BackendTokenLedgerEntry, BackupListFileContract, BackupListLookupError,
        BackupListLookupPort, BackupListLookupRequest, ExportHistoryJobContract,
        ExportHistoryLookupError, ExportHistoryLookupRequest,
    };

    #[derive(Default)]
    struct StubBackupJobStatusLookupPort;

    #[derive(Default)]
    struct StubExportHistoryLookupPort;

    #[derive(Default)]
    struct StubBackupListLookupPort;

    #[derive(Default)]
    struct StubBackendRuntimePort;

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
    impl BackendRuntimePort for StubBackendRuntimePort {
        async fn stream_text(
            &self,
            _request: &crate::BackendTextGenerateRequest,
        ) -> Result<crate::BackendTextStream, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn create_message_start(
            &self,
            _request: &BackendMessageStartRequest,
        ) -> Result<BackendMessageStartResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn finalize_chat_message(
            &self,
            _request: &BackendChatFinalizeRequest,
        ) -> Result<BackendChatFinalizeResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn persist_chat_message_content(
            &self,
            _request: &BackendMessageContentRequest,
        ) -> Result<BackendMessageContentResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn cancel_chat_message(
            &self,
            _request: &BackendMessageCancelRequest,
        ) -> Result<BackendMessageCancelResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn record_token_usage(
            &self,
            _plan: &blackbox_runtime_kernel::ChatStreamWritePlan,
        ) -> Result<BackendTokenLedgerEntry, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn generate_text(
            &self,
            _request: &BackendTextGenerateRequest,
        ) -> Result<BackendTextGenerateResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn start_backup_runtime(
            &self,
            request: &BackendBackupStartRequest,
        ) -> Result<BackendBackupStartResponse, BackendRuntimeError> {
            Ok(BackendBackupStartResponse {
                job_id: "00000000-0000-0000-0000-000000000322".to_string(),
                status: "pending".to_string(),
                target_date: request.target_date.clone(),
            })
        }

        async fn start_export_runtime(
            &self,
            request: &BackendExportStartRequest,
        ) -> Result<BackendExportStartResponse, BackendRuntimeError> {
            Ok(BackendExportStartResponse {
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
            request: &BackendRestoreStartRequest,
        ) -> Result<BackendRestoreStartResponse, BackendRuntimeError> {
            Ok(BackendRestoreStartResponse {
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
            _request: &BackendImportExecuteRequest,
            _storage_path: &str,
        ) -> Result<BackendImportExecuteResponse, BackendRuntimeError> {
            Ok(BackendImportExecuteResponse {
                job_id: "00000000-0000-0000-0000-000000000324".to_string(),
                status: "ok".to_string(),
                message: Some("Import (replace) completed".to_string()),
                warnings: vec![],
                error: None,
            })
        }

        async fn preview_cleanup_retention(
            &self,
            _request: &BackendCleanupRetentionPreviewRequest,
            _storage_path: &str,
        ) -> Result<BackendCleanupRetentionPreviewResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn execute_cleanup_retention(
            &self,
            _request: &BackendCleanupRetentionExecuteRequest,
            _storage_path: &str,
        ) -> Result<BackendCleanupRetentionExecuteResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }

        async fn drill_cleanup_quarantine_rollback(
            &self,
            _request: &BackendCleanupQuarantineRollbackDrillRequest,
            _storage_path: &str,
        ) -> Result<BackendCleanupQuarantineRollbackDrillResponse, BackendRuntimeError> {
            unreachable!("not used in backup public api tests")
        }
    }

    fn state_with_backup_public_read_ports() -> AppState {
        let mut state = AppState::test_stub();
        state.backup_job_status_lookup = Some(Arc::new(StubBackupJobStatusLookupPort));
        state.export_history_lookup = Some(Arc::new(StubExportHistoryLookupPort));
        state.backup_list_lookup = Some(Arc::new(StubBackupListLookupPort));
        state
    }

    fn state_with_export_start_port() -> AppState {
        let mut state = AppState::test_stub();
        state.backend_runtime = Some(Arc::new(StubBackendRuntimePort));
        state
    }

    fn state_with_backup_start_port() -> AppState {
        let mut state = AppState::test_stub();
        state.backend_runtime = Some(Arc::new(StubBackendRuntimePort));
        state
    }

    fn state_with_restore_start_port() -> AppState {
        let mut state = state_with_backup_start_port();
        state.backup_list_lookup = Some(Arc::new(StubBackupListLookupPort));
        state
    }

    fn state_with_import_port(storage_path: &str) -> AppState {
        let mut state = AppState::test_stub();
        state.storage_path = storage_path.to_string();
        state.backend_runtime = Some(Arc::new(StubBackendRuntimePort));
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
    async fn public_backup_list_handler_materializes_current_public_shape() {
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
                State(AppState::test_stub()),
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
            Method::GET,
            HeaderMap::new(),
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
    async fn public_export_download_handler_forwards_range_header_to_serve_file() {
        let temp_dir =
            std::env::temp_dir().join(format!("blackbox-export-range-{}", Uuid::new_v4()));
        let user = sample_user();
        let job_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000099").expect("uuid should parse");
        let export_dir = temp_dir.join("exports").join(user.id.to_string());
        std::fs::create_dir_all(&export_dir).expect("export dir should exist");
        let archive_path = export_dir.join(format!("{job_id}.tar.gz"));
        std::fs::write(&archive_path, b"archive-bytes").expect("archive should be written");

        let mut headers = HeaderMap::new();
        headers.insert(header::RANGE, HeaderValue::from_static("bytes=0-9"));
        let response = download_export(
            Path(job_id),
            State(state_with_storage_path(
                temp_dir.to_str().expect("utf8 path"),
            )),
            user,
            Method::GET,
            headers,
        )
        .await
        .expect("range download should succeed");

        assert_eq!(response.status(), StatusCode::PARTIAL_CONTENT);
        assert_eq!(
            response
                .headers()
                .get(header::CONTENT_RANGE)
                .and_then(|value| value.to_str().ok()),
            Some("bytes 0-9/13")
        );
        let body = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("body bytes");
        assert_eq!(body.as_ref(), b"archive-by");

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
            Method::GET,
            HeaderMap::new(),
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
            Method::GET,
            HeaderMap::new(),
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
            Method::GET,
            HeaderMap::new(),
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
            Method::GET,
            HeaderMap::new(),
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
            Method::GET,
            HeaderMap::new(),
        )
        .await
        .expect_err("non-completed export should fail");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Export not ready, status: failed");
    }

    #[tokio::test]
    async fn public_export_trigger_handler_requires_backend_runtime_service() {
        let err = trigger_export(State(AppState::test_stub()), sample_user())
            .await
            .expect_err("missing service should fail");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "backend runtime service is not configured");
    }

    #[tokio::test]
    async fn public_backup_trigger_handler_requires_backend_runtime_service() {
        let err = trigger_backup(
            State(AppState::test_stub()),
            sample_user(),
            Json(BackupStartPublicRequest {
                target_date: "2026-04-15".to_string(),
            }),
        )
        .await
        .expect_err("missing service should fail");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "backend runtime service is not configured");
    }

    #[tokio::test]
    async fn public_backup_list_handler_requires_configured_service() {
        let err = get_backup_list(State(AppState::test_stub()), sample_user())
            .await
            .expect_err("missing service should fail");

        assert_eq!(err.status, axum::http::StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "backup list lookup service is not configured");
    }
}
