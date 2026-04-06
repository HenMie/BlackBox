use std::sync::Arc;

use axum::{
    Json,
    extract::{Path, State},
};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;
use crate::{
    AsyncJobBackupStatusLookupError, AsyncJobBackupStatusLookupPort,
    AsyncJobBackupStatusLookupRequest, AsyncJobBackupStatusResponseContract,
    AsyncJobExportHistoryLookupPort, BackupListLookupPort, BackupListLookupRequest,
    BackupListResponseContract, ExportHistoryLookupError, ExportHistoryLookupRequest,
    ExportHistoryResponseContract, async_job_backup_job_status_contracts,
    materialize_async_job_backup_status, materialize_backup_list_response,
    materialize_export_history_response,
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
    use std::sync::Arc;

    use async_trait::async_trait;
    use axum::{
        Json,
        extract::{Path, State},
    };
    use chrono::Utc;
    use serde_json::json;
    use uuid::Uuid;

    use super::{get_backup_list, get_export_history, get_job_status};
    use crate::app::AppState;
    use crate::public_api::middleware::AuthUser;
    use crate::{
        AsyncJobBackupStatusJobContract, AsyncJobBackupStatusLookupError,
        AsyncJobBackupStatusLookupPort, AsyncJobBackupStatusLookupRequest,
        AsyncJobExportHistoryLookupPort, BackupListFileContract, BackupListLookupError,
        BackupListLookupPort, BackupListLookupRequest, ExportHistoryJobContract,
        ExportHistoryLookupError, ExportHistoryLookupRequest,
    };
    use blackbox_runtime_kernel::RuntimeMode;

    #[derive(Default)]
    struct StubBackupJobStatusLookupPort;

    #[derive(Default)]
    struct StubExportHistoryLookupPort;

    #[derive(Default)]
    struct StubBackupListLookupPort;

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

    fn state_with_backup_public_read_ports() -> AppState {
        let mut state = AppState::test_stub(RuntimeMode::ReadOnlyParity);
        state.backup_job_status_lookup = Some(Arc::new(StubBackupJobStatusLookupPort));
        state.export_history_lookup = Some(Arc::new(StubExportHistoryLookupPort));
        state.backup_list_lookup = Some(Arc::new(StubBackupListLookupPort));
        state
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
