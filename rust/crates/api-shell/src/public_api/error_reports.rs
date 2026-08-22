use axum::{
    Json,
    extract::State,
    http::{HeaderMap, HeaderName, StatusCode},
};
use serde::{Deserialize, Serialize};
use sqlx::PgPool;
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::app::AppState;

const DEFAULT_LEVEL: ErrorLevel = ErrorLevel::Error;
const FRONTEND_SOURCE: &str = "frontend";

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

fn validate_error_report_request(request: &ErrorReportCreate) -> Result<(), ApiError> {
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
    Ok(())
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
        (status = 422, description = "Validation failed (message > 2000 chars, non-object context, ...)", body = ErrorBody),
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
    validate_error_report_request(&request)?;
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
    .bind(FRONTEND_SOURCE)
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
        Json,
        extract::State,
        http::{HeaderMap, StatusCode},
    };
    use chrono::Utc;
    use serde_json::json;
    use uuid::Uuid;

    use super::{ErrorLevel, ErrorReportCreate, create_error_report};
    use crate::{app::AppState, public_api::middleware::AuthUser};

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

    #[tokio::test]
    async fn public_error_report_rejects_oversized_message_before_db_pool() {
        let err = create_error_report(
            State(AppState::test_stub()),
            sample_user(),
            HeaderMap::new(),
            Json(ErrorReportCreate {
                level: ErrorLevel::Error,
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
}
