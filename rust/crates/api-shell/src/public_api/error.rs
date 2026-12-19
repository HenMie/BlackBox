use axum::{
    Json,
    http::{HeaderName, HeaderValue, StatusCode},
    response::{IntoResponse, Response},
};
use serde::Serialize;
use uuid::Uuid;

#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct ErrorBody {
    pub code: &'static str,
    pub message: String,
    pub request_id: String,
    pub retryable: bool,
    pub detail: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub field_errors: Option<serde_json::Value>,
}

#[derive(Debug, Clone)]
pub(crate) struct ServerErrorMetadata {
    pub code: &'static str,
    pub detail: String,
    pub request_id: String,
}

#[derive(Debug)]
pub struct ApiError {
    pub status: StatusCode,
    pub detail: String,
    /// Optional stable public code. `None` keeps the status-based legacy code.
    pub code: Option<&'static str>,
}

impl ApiError {
    fn with_status(status: StatusCode, detail: impl Into<String>) -> Self {
        Self {
            status,
            detail: detail.into(),
            code: None,
        }
    }

    pub fn with_code(status: StatusCode, code: &'static str, detail: impl Into<String>) -> Self {
        Self {
            status,
            detail: detail.into(),
            code: Some(code),
        }
    }

    pub fn unauthorized(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::UNAUTHORIZED, detail)
    }

    pub fn unauthorized_with_code(code: &'static str, detail: impl Into<String>) -> Self {
        Self::with_code(StatusCode::UNAUTHORIZED, code, detail)
    }

    pub fn forbidden(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::FORBIDDEN, detail)
    }

    pub fn conflict(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::CONFLICT, detail)
    }

    pub fn bad_request(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::BAD_REQUEST, detail)
    }

    pub fn not_found(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::NOT_FOUND, detail)
    }

    pub fn internal(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::INTERNAL_SERVER_ERROR, detail)
    }

    pub fn unavailable(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::SERVICE_UNAVAILABLE, detail)
    }

    pub fn unprocessable(detail: impl Into<String>) -> Self {
        Self::with_status(StatusCode::UNPROCESSABLE_ENTITY, detail)
    }
}

impl IntoResponse for ApiError {
    fn into_response(self) -> Response {
        let request_id = Uuid::new_v4().to_string();
        let retryable = self.status.is_server_error()
            || matches!(
                self.status,
                StatusCode::TOO_MANY_REQUESTS | StatusCode::SERVICE_UNAVAILABLE
            );
        let code = self.code.unwrap_or(match self.status {
            StatusCode::BAD_REQUEST => "bad_request",
            StatusCode::UNAUTHORIZED => "unauthorized",
            StatusCode::FORBIDDEN => "forbidden",
            StatusCode::NOT_FOUND => "not_found",
            StatusCode::CONFLICT => "conflict",
            StatusCode::UNPROCESSABLE_ENTITY => "validation_error",
            _ if retryable => "service_unavailable",
            _ => "request_error",
        });
        let server_error_detail = self.status.is_server_error().then(|| self.detail.clone());
        let body = Json(ErrorBody {
            code,
            message: self.detail.clone(),
            request_id: request_id.clone(),
            retryable,
            detail: self.detail,
            field_errors: None,
        });
        let mut response = (self.status, body).into_response();
        if let Ok(value) = HeaderValue::from_str(&request_id) {
            response
                .headers_mut()
                .insert(HeaderName::from_static("x-request-id"), value);
        }
        if let Some(detail) = server_error_detail {
            response.extensions_mut().insert(ServerErrorMetadata {
                code,
                detail,
                request_id,
            });
        }
        response
    }
}

impl From<sqlx::Error> for ApiError {
    fn from(err: sqlx::Error) -> Self {
        eprintln!("public_api database error: {err}");
        Self::internal("Database operation failed")
    }
}

impl From<redis::RedisError> for ApiError {
    fn from(err: redis::RedisError) -> Self {
        eprintln!("public_api cache error: {err}");
        Self::unavailable("Cache service unavailable")
    }
}

impl From<blackbox_auth::AuthTokenError> for ApiError {
    fn from(_: blackbox_auth::AuthTokenError) -> Self {
        Self::unauthorized("Invalid or expired token")
    }
}

#[cfg(test)]
mod tests {
    use std::io;

    use axum::{body::to_bytes, http::StatusCode, response::IntoResponse};
    use serde_json::Value;

    use super::ApiError;

    #[tokio::test]
    async fn sqlx_error_returns_500_with_static_message_and_hides_sql_details() {
        let raw_detail = "relation \"secret_credentials_table\" does not exist in SELECT * FROM secret_credentials_table";
        let api_err = ApiError::from(sqlx::Error::Protocol(raw_detail.to_string()));
        assert_eq!(api_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(api_err.detail, "Database operation failed");

        let response = api_err.into_response();
        assert_eq!(response.status(), StatusCode::INTERNAL_SERVER_ERROR);
        let body_bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("response body should read");
        let body_text = String::from_utf8(body_bytes.to_vec()).expect("valid utf8");
        let payload: Value = serde_json::from_str(&body_text).expect("valid json");

        assert_eq!(payload["message"], "Database operation failed");
        assert_eq!(payload["detail"], "Database operation failed");
        assert!(!body_text.contains("secret_credentials_table"));
        assert!(!body_text.contains("SELECT"));
    }

    #[tokio::test]
    async fn redis_error_returns_503_with_static_message_and_hides_redis_details() {
        let io_err = io::Error::new(
            io::ErrorKind::ConnectionRefused,
            "connection refused to redis://internal-redis.prod:6379/0",
        );
        let api_err = ApiError::from(redis::RedisError::from(io_err));
        assert_eq!(api_err.status, StatusCode::SERVICE_UNAVAILABLE);
        assert_eq!(api_err.detail, "Cache service unavailable");

        let response = api_err.into_response();
        assert_eq!(response.status(), StatusCode::SERVICE_UNAVAILABLE);
        let body_bytes = to_bytes(response.into_body(), usize::MAX)
            .await
            .expect("response body should read");
        let body_text = String::from_utf8(body_bytes.to_vec()).expect("valid utf8");
        let payload: Value = serde_json::from_str(&body_text).expect("valid json");

        assert_eq!(payload["message"], "Cache service unavailable");
        assert_eq!(payload["detail"], "Cache service unavailable");
        assert!(!body_text.contains("internal-redis.prod"));
        assert!(!body_text.contains("6379"));
        assert!(!body_text.contains("connection refused"));
    }
}
