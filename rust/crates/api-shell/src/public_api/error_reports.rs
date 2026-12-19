use axum::{
    Json,
    extract::{Request, State},
    http::{HeaderMap, HeaderName, StatusCode},
    middleware::Next,
    response::Response,
};
use blackbox_auth::{AuthTokenSettings, decode_token};
use serde::{Deserialize, Serialize};
use sqlx::PgPool;
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody, ServerErrorMetadata},
    middleware::AuthUser,
};
use crate::app::AppState;

const DEFAULT_LEVEL: ErrorLevel = ErrorLevel::Error;
const FRONTEND_SOURCE: &str = "frontend";
const BACKEND_SOURCE: &str = "backend";
const BACKEND_ERROR_LEVEL: &str = "error";

#[derive(Debug, Deserialize, Clone, Copy, utoipa::ToSchema)]
#[serde(rename_all = "lowercase")]
pub enum ErrorLevel {
    Debug,
    Info,
    Warning,
    Error,
    Critical,
}

impl ErrorLevel {
    fn as_str(self) -> &'static str {
        match self {
            Self::Debug => "debug",
            Self::Info => "info",
            Self::Warning => "warning",
            Self::Error => "error",
            Self::Critical => "critical",
        }
    }
}

fn default_level() -> ErrorLevel {
    DEFAULT_LEVEL
}

#[derive(Debug, Deserialize, utoipa::ToSchema)]
#[serde(deny_unknown_fields)]
pub struct ErrorReportCreate {
    /// Defaults to `error` when omitted.
    #[serde(default = "default_level")]
    #[schema(required = false)]
    pub level: ErrorLevel,
    /// Client origin (`frontend`, `web`, or `ios`). Defaults to `frontend` when omitted.
    #[serde(default)]
    #[schema(required = false)]
    pub source: Option<String>,
    pub message: String,
    pub stack_trace: Option<String>,
    pub path: Option<String>,
    /// Free-form object, e.g. app version / OS / device metadata.
    pub context: Option<serde_json::Value>,
}

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct ErrorReportResponse {
    pub status: &'static str,
}

pub(crate) fn normalize_client_source(raw: Option<&str>) -> Result<&'static str, ApiError> {
    match raw {
        None => Ok(FRONTEND_SOURCE),
        Some(value) => match value.trim().to_ascii_lowercase().as_str() {
            "frontend" => Ok("frontend"),
            "web" => Ok("web"),
            "ios" => Ok("ios"),
            _ => Err(ApiError::unprocessable(
                "source must be one of: frontend, web, ios",
            )),
        },
    }
}

fn validate_error_report_request(request: &ErrorReportCreate) -> Result<&'static str, ApiError> {
    let source = normalize_client_source(request.source.as_deref())?;
    if request.message.chars().count() > 2_000 {
        return Err(ApiError::unprocessable(
            "message must be at most 2000 characters",
        ));
    }
    if let Some(stack_trace) = &request.stack_trace
        && stack_trace.chars().count() > 10_000
    {
        return Err(ApiError::unprocessable(
            "stack_trace must be at most 10000 characters",
        ));
    }
    if let Some(path) = &request.path
        && path.chars().count() > 500
    {
        return Err(ApiError::unprocessable(
            "path must be at most 500 characters",
        ));
    }
    if let Some(context) = &request.context
        && !context.is_object()
    {
        return Err(ApiError::unprocessable("context must be an object"));
    }
    Ok(source)
}

fn header_value(headers: &HeaderMap, name: &str) -> Option<String> {
    headers
        .get(name)
        .and_then(|value| value.to_str().ok())
        .filter(|value| !value.is_empty())
        .map(ToOwned::to_owned)
}

fn truncate_chars(value: String, max_chars: usize) -> String {
    value.chars().take(max_chars).collect()
}

fn request_id_from_headers(headers: &HeaderMap) -> String {
    header_value(headers, "x-request-id")
        .map(|value| truncate_chars(value, 36))
        .unwrap_or_else(|| Uuid::new_v4().to_string())
}

pub(crate) fn valid_request_id(raw: Option<&str>) -> Option<String> {
    let trimmed = raw?.trim();
    if trimmed.is_empty() || trimmed.len() > 36 {
        return None;
    }
    if trimmed
        .bytes()
        .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.'))
    {
        Some(trimmed.to_owned())
    } else {
        None
    }
}

fn ip_address_from_headers(headers: &HeaderMap) -> Option<String> {
    header_value(headers, "x-real-ip")
        .or_else(|| {
            header_value(headers, "x-forwarded-for")
                .map(|value| value.split(',').next().unwrap_or("").trim().to_string())
        })
        .filter(|value| !value.is_empty())
        .map(|value| truncate_chars(value, 45))
}

fn user_agent_from_headers(headers: &HeaderMap) -> Option<String> {
    header_value(headers, "user-agent").map(|value| truncate_chars(value, 500))
}

fn user_id_from_authorization(value: &str, auth_settings: &AuthTokenSettings) -> Option<Uuid> {
    let token = value.strip_prefix("Bearer ")?;
    let claims = decode_token(token, auth_settings).ok()?;
    if claims.token_type != "access" {
        return None;
    }
    claims.sub.parse().ok()
}

pub(crate) fn should_skip_backend_error_capture(path: &str) -> bool {
    let path_only = path.split('?').next().unwrap_or(path);
    path_only == "/api/v1/error-reports"
        || path_only.starts_with("/api/v1/error-reports/")
        || path_only == "/api/v1/admin/error-logs"
        || path_only.starts_with("/api/v1/admin/error-logs/")
}

fn fallback_server_error_message(status: StatusCode, code: Option<&str>) -> String {
    match code.filter(|value| !value.is_empty()) {
        Some(code) => format!("HTTP {} ({code})", status.as_u16()),
        None => format!(
            "HTTP {} {}",
            status.as_u16(),
            status.canonical_reason().unwrap_or("Server Error")
        ),
    }
}

pub(crate) fn sanitize_backend_error_message(
    status: StatusCode,
    code: Option<&str>,
    raw_detail: Option<&str>,
) -> String {
    let Some(raw) = raw_detail else {
        return fallback_server_error_message(status, code);
    };
    let normalized = raw
        .chars()
        .map(|ch| if ch.is_control() { ' ' } else { ch })
        .collect::<String>()
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ");
    if normalized.is_empty() {
        return fallback_server_error_message(status, code);
    }
    let lower = normalized.to_ascii_lowercase();
    const SENSITIVE_MARKERS: [&str; 22] = [
        "sqlx",
        "postgres://",
        "postgresql://",
        "redis://",
        "rediss://",
        "relation \"",
        "column \"",
        "insert into",
        "delete from",
        "syntax error at",
        "duplicate key value",
        "connection refused",
        "bearer ",
        "sk-",
        "api_key",
        "apikey",
        "x-api-key",
        "authorization:",
        "password=",
        "secret=",
        "token=",
        "key=",
    ];
    let has_sql_statement = (lower.contains("select ") && lower.contains(" from "))
        || (lower.contains("update ") && lower.contains(" set "));
    let has_url_userinfo = lower.contains("://") && lower.contains('@');
    if has_sql_statement
        || has_url_userinfo
        || SENSITIVE_MARKERS
            .iter()
            .any(|marker| lower.contains(marker))
    {
        return fallback_server_error_message(status, code);
    }
    let cleaned = normalized
        .split(' ')
        .map(|token| {
            let token_lower = token.to_ascii_lowercase();
            if (token_lower.starts_with("http://") || token_lower.starts_with("https://"))
                && let Some((without_query, _)) = token.split_once('?')
            {
                without_query
            } else {
                token
            }
        })
        .collect::<Vec<_>>()
        .join(" ");
    truncate_chars(cleaned, 500)
}

#[derive(Debug, Clone, PartialEq)]
pub(crate) struct BackendServerErrorRecord {
    pub level: &'static str,
    pub source: &'static str,
    pub message: String,
    pub request_id: Option<String>,
    pub path: String,
    pub method: String,
    pub status_code: i32,
    pub user_id: Option<Uuid>,
    pub ip_address: Option<String>,
    pub user_agent: Option<String>,
    pub context: Option<serde_json::Value>,
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn build_backend_server_error_record(
    status: StatusCode,
    method: &str,
    raw_path: &str,
    response_request_id: Option<&str>,
    request_request_id: Option<&str>,
    metadata: Option<&ServerErrorMetadata>,
    user_id: Option<Uuid>,
    ip_address: Option<String>,
    user_agent: Option<String>,
) -> Option<BackendServerErrorRecord> {
    if !status.is_server_error() || should_skip_backend_error_capture(raw_path) {
        return None;
    }
    let path_only = raw_path.split('?').next().unwrap_or(raw_path);
    let code = metadata.map(|meta| meta.code);
    let message =
        sanitize_backend_error_message(status, code, metadata.map(|meta| meta.detail.as_str()));
    let request_id = valid_request_id(response_request_id)
        .or_else(|| valid_request_id(metadata.map(|meta| meta.request_id.as_str())))
        .or_else(|| valid_request_id(request_request_id));
    let context = code.map(|value| serde_json::json!({ "error_code": value }));

    Some(BackendServerErrorRecord {
        level: BACKEND_ERROR_LEVEL,
        source: BACKEND_SOURCE,
        message,
        request_id,
        path: truncate_chars(path_only.to_owned(), 500),
        method: truncate_chars(method.to_owned(), 10),
        status_code: i32::from(status.as_u16()),
        user_id,
        ip_address,
        user_agent,
        context,
    })
}

async fn insert_backend_error_log(
    pool: &PgPool,
    record: &BackendServerErrorRecord,
) -> Result<(), sqlx::Error> {
    sqlx::query(
        "INSERT INTO error_logs \
         (id, level, source, message, stack_trace, request_id, path, method, \
          status_code, user_id, ip_address, user_agent, context) \
         VALUES ($1, $2, $3, $4, NULL, $5, $6, $7, $8, $9, $10, $11, $12)",
    )
    .bind(Uuid::new_v4())
    .bind(record.level)
    .bind(record.source)
    .bind(&record.message)
    .bind(&record.request_id)
    .bind(&record.path)
    .bind(&record.method)
    .bind(record.status_code)
    .bind(record.user_id)
    .bind(&record.ip_address)
    .bind(&record.user_agent)
    .bind(&record.context)
    .execute(pool)
    .await?;
    Ok(())
}

pub async fn capture_backend_server_errors(
    State(state): State<AppState>,
    request: Request,
    next: Next,
) -> Response {
    let path = request.uri().path().to_owned();
    if state.db_pool.is_none() || should_skip_backend_error_capture(&path) {
        return next.run(request).await;
    }

    let method = request.method().as_str().to_owned();
    let req_request_id = header_value(request.headers(), "x-request-id");
    let ip_address = ip_address_from_headers(request.headers());
    let user_agent = user_agent_from_headers(request.headers());
    let auth_header = header_value(request.headers(), "authorization");

    let response = next.run(request).await;
    if !response.status().is_server_error() {
        return response;
    }

    let res_request_id = header_value(response.headers(), "x-request-id");
    let metadata = response.extensions().get::<ServerErrorMetadata>().cloned();
    let user_id = auth_header.as_deref().and_then(|value| {
        state
            .auth_settings
            .as_ref()
            .and_then(|settings| user_id_from_authorization(value, settings))
    });

    if let (Some(pool), Some(record)) = (
        state.db_pool.clone(),
        build_backend_server_error_record(
            response.status(),
            &method,
            &path,
            res_request_id.as_deref(),
            req_request_id.as_deref(),
            metadata.as_ref(),
            user_id,
            ip_address,
            user_agent,
        ),
    ) {
        tokio::spawn(async move {
            if let Err(err) = insert_backend_error_log(&pool, &record).await {
                eprintln!("backend 5xx error_logs insert failed: {err}");
            }
        });
    }

    response
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

#[utoipa::path(
    post,
    path = "/api/v1/error-reports",
    tag = "error-reports",
    request_body = ErrorReportCreate,
    responses(
        (status = 201, description = "Report persisted (x-request-id header echoes the report id)", body = ErrorReportResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 422, description = "Validation failed (invalid source, message > 2000 chars, non-object context, ...)", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_error_report(
    State(state): State<AppState>,
    user: AuthUser,
    headers: HeaderMap,
    Json(request): Json<ErrorReportCreate>,
) -> Result<
    (
        StatusCode,
        [(HeaderName, String); 1],
        Json<ErrorReportResponse>,
    ),
    ApiError,
> {
    let source = validate_error_report_request(&request)?;
    let pool = db_pool(&state)?;
    let request_id = request_id_from_headers(&headers);
    let ip_address = ip_address_from_headers(&headers);
    let user_agent = user_agent_from_headers(&headers);

    sqlx::query(
        "INSERT INTO error_logs \
         (id, level, source, message, stack_trace, request_id, path, method, \
          status_code, user_id, ip_address, user_agent, context) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, NULL, NULL, $8, $9, $10, $11)",
    )
    .bind(Uuid::new_v4())
    .bind(request.level.as_str())
    .bind(source)
    .bind(&request.message)
    .bind(&request.stack_trace)
    .bind(&request_id)
    .bind(&request.path)
    .bind(user.id)
    .bind(&ip_address)
    .bind(&user_agent)
    .bind(&request.context)
    .execute(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to persist error report"))?;

    Ok((
        StatusCode::CREATED,
        [(HeaderName::from_static("x-request-id"), request_id)],
        Json(ErrorReportResponse { status: "reported" }),
    ))
}

#[cfg(test)]
mod tests {
    use axum::{
        Json, Router,
        body::Body,
        extract::State,
        http::{HeaderMap, Request, StatusCode},
        middleware,
        response::IntoResponse,
        routing::get,
    };
    use chrono::Utc;
    use serde_json::json;
    use tower::ServiceExt;
    use uuid::Uuid;

    use super::{
        ErrorLevel, ErrorReportCreate, build_backend_server_error_record,
        capture_backend_server_errors, create_error_report, normalize_client_source,
        sanitize_backend_error_message, should_skip_backend_error_capture, valid_request_id,
    };
    use crate::{
        app::AppState,
        public_api::{
            error::{ApiError, ServerErrorMetadata},
            middleware::AuthUser,
        },
    };

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000111").expect("uuid should parse"),
            email: "error-reports@example.com".to_string(),
            username: "error-reports".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[test]
    fn client_source_defaults_to_frontend_normalizes_valid_and_rejects_backend_spoofing() {
        assert_eq!(normalize_client_source(None).unwrap(), "frontend");
        assert_eq!(
            normalize_client_source(Some("frontend")).unwrap(),
            "frontend"
        );
        assert_eq!(normalize_client_source(Some("  WEB  ")).unwrap(), "web");
        assert_eq!(normalize_client_source(Some(" iOS ")).unwrap(), "ios");

        for invalid in [
            "backend",
            "BACKEND",
            " backend ",
            "",
            "   ",
            "android",
            "worker",
        ] {
            let err = normalize_client_source(Some(invalid))
                .expect_err("invalid or spoofed source must be rejected");
            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
            assert_eq!(err.detail, "source must be one of: frontend, web, ios");
        }
    }

    #[tokio::test]
    async fn public_error_report_rejects_backend_source_before_db_pool() {
        let err = create_error_report(
            State(AppState::test_stub()),
            sample_user(),
            HeaderMap::new(),
            Json(ErrorReportCreate {
                level: ErrorLevel::Error,
                source: Some("backend".to_string()),
                message: "spoofed backend error".to_string(),
                stack_trace: None,
                path: None,
                context: None,
            }),
        )
        .await
        .expect_err("backend source spoofing should fail with 422 before db pool");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "source must be one of: frontend, web, ios");
    }

    #[tokio::test]
    async fn public_error_report_rejects_oversized_message_before_db_pool() {
        let err = create_error_report(
            State(AppState::test_stub()),
            sample_user(),
            HeaderMap::new(),
            Json(ErrorReportCreate {
                level: ErrorLevel::Error,
                source: Some("ios".to_string()),
                message: "x".repeat(2_001),
                stack_trace: None,
                path: None,
                context: None,
            }),
        )
        .await
        .expect_err("invalid report should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "message must be at most 2000 characters");
    }

    #[tokio::test]
    async fn public_error_report_rejects_non_object_context_before_db_pool() {
        let err = create_error_report(
            State(AppState::test_stub()),
            sample_user(),
            HeaderMap::new(),
            Json(ErrorReportCreate {
                level: ErrorLevel::Warning,
                source: Some("web".to_string()),
                message: "frontend failure".to_string(),
                stack_trace: None,
                path: Some("/chat".to_string()),
                context: Some(json!(["not", "an", "object"])),
            }),
        )
        .await
        .expect_err("invalid context should fail before db pool is required");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "context must be an object");
    }

    #[tokio::test]
    async fn public_error_report_valid_payload_requires_db_pool() {
        let err = create_error_report(
            State(AppState::test_stub()),
            sample_user(),
            HeaderMap::new(),
            Json(ErrorReportCreate {
                level: ErrorLevel::Error,
                source: Some("ios".to_string()),
                message: "frontend failure".to_string(),
                stack_trace: Some("stack".to_string()),
                path: Some("/chat".to_string()),
                context: Some(json!({"source": "test"})),
            }),
        )
        .await
        .expect_err("valid payload should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn backend_5xx_capture_skips_error_reporting_and_admin_error_log_paths() {
        for skipped in [
            "/api/v1/error-reports",
            "/api/v1/error-reports?foo=1",
            "/api/v1/admin/error-logs",
            "/api/v1/admin/error-logs/stats",
            "/api/v1/admin/error-logs/cleanup",
            "/api/v1/admin/error-logs/550e8400-e29b-41d4-a716-446655440000",
        ] {
            assert!(
                should_skip_backend_error_capture(skipped),
                "path {skipped} must be skipped to prevent recursive logging loops"
            );
        }

        for captured in [
            "/api/v1/conversations",
            "/api/v1/auth/login",
            "/api/v1/admin/users",
            "/api/v1/diary/generate",
        ] {
            assert!(
                !should_skip_backend_error_capture(captured),
                "path {captured} should remain eligible for backend 5xx capture"
            );
        }
    }

    #[test]
    fn sanitize_backend_error_message_preserves_safe_copy_and_redacts_driver_or_secrets() {
        assert_eq!(
            sanitize_backend_error_message(
                StatusCode::INTERNAL_SERVER_ERROR,
                Some("service_unavailable"),
                Some("Database operation failed"),
            ),
            "Database operation failed"
        );
        assert_eq!(
            sanitize_backend_error_message(
                StatusCode::INTERNAL_SERVER_ERROR,
                Some("service_unavailable"),
                Some("Failed to update admin user"),
            ),
            "Failed to update admin user"
        );
        assert_eq!(
            sanitize_backend_error_message(
                StatusCode::INTERNAL_SERVER_ERROR,
                Some("service_unavailable"),
                Some("relation \"users\" does not exist in SELECT * FROM users"),
            ),
            "HTTP 500 (service_unavailable)"
        );
        assert_eq!(
            sanitize_backend_error_message(
                StatusCode::SERVICE_UNAVAILABLE,
                Some("service_unavailable"),
                Some("connection refused to redis://internal:6379/0"),
            ),
            "HTTP 503 (service_unavailable)"
        );
        assert_eq!(
            sanitize_backend_error_message(
                StatusCode::BAD_GATEWAY,
                None,
                Some("upstream failed with Bearer eyJhbGciOiJIUzI1NiJ9"),
            ),
            "HTTP 502 Bad Gateway"
        );
        assert_eq!(
            sanitize_backend_error_message(
                StatusCode::BAD_GATEWAY,
                None,
                Some("Upstream call to https://api.example.com/v1/chat?secret_q=1 failed"),
            ),
            "Upstream call to https://api.example.com/v1/chat failed"
        );
    }

    #[test]
    fn build_backend_server_error_record_strips_query_string_and_validates_request_id() {
        let api_response = ApiError::internal("Database operation failed").into_response();
        let meta = api_response
            .extensions()
            .get::<ServerErrorMetadata>()
            .expect("5xx ApiError must attach ServerErrorMetadata")
            .clone();

        let record = build_backend_server_error_record(
            StatusCode::INTERNAL_SERVER_ERROR,
            "POST",
            "/api/v1/media/upload?api_key=super-secret-token",
            Some(&meta.request_id),
            Some("bad header with spaces"),
            Some(&meta),
            Some(sample_user().id),
            Some("127.0.0.1".to_string()),
            Some("BlackBox-iOS/1.0".to_string()),
        )
        .expect("5xx response on normal path should produce backend error record");

        assert_eq!(record.source, "backend");
        assert_eq!(record.level, "error");
        assert_eq!(record.path, "/api/v1/media/upload");
        assert!(!record.path.contains("super-secret-token"));
        assert_eq!(record.method, "POST");
        assert_eq!(record.status_code, 500);
        assert_eq!(record.request_id.as_deref(), Some(meta.request_id.as_str()));
        assert_eq!(record.message, "Database operation failed");
        assert_eq!(
            record.context,
            Some(json!({ "error_code": "service_unavailable" }))
        );

        assert!(
            build_backend_server_error_record(
                StatusCode::BAD_REQUEST,
                "POST",
                "/api/v1/conversations",
                None,
                None,
                None,
                None,
                None,
                None,
            )
            .is_none(),
            "4xx responses must not produce backend 5xx error logs"
        );
        assert!(
            build_backend_server_error_record(
                StatusCode::INTERNAL_SERVER_ERROR,
                "POST",
                "/api/v1/error-reports",
                None,
                None,
                None,
                None,
                None,
                None,
            )
            .is_none(),
            "error-reports path must be excluded from backend 5xx capture"
        );

        assert_eq!(
            valid_request_id(Some("req_123-abc.9")).as_deref(),
            Some("req_123-abc.9")
        );
        assert_eq!(valid_request_id(Some("has space")), None);
        assert_eq!(valid_request_id(Some(&"a".repeat(37))), None);
    }

    #[tokio::test]
    async fn capture_backend_server_errors_middleware_preserves_responses_without_blocking() {
        let state = AppState::test_stub();
        let router = Router::new()
            .route(
                "/api/v1/fail",
                get(|| async { ApiError::internal("Simulated failure") }),
            )
            .route("/api/v1/ok", get(|| async { StatusCode::OK }))
            .layer(middleware::from_fn_with_state(
                state.clone(),
                capture_backend_server_errors,
            ))
            .with_state(state);

        let fail_res = router
            .clone()
            .oneshot(
                Request::builder()
                    .uri("/api/v1/fail?token=do-not-log")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(fail_res.status(), StatusCode::INTERNAL_SERVER_ERROR);
        assert!(fail_res.headers().contains_key("x-request-id"));

        let ok_res = router
            .oneshot(
                Request::builder()
                    .uri("/api/v1/ok")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(ok_res.status(), StatusCode::OK);
    }
}
