use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ErrorReportCreateContract {
    pub level: String,
    pub message: String,
    pub stack_trace: Option<String>,
    pub path: Option<String>,
    pub context: Option<Value>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorReportResponseContract {
    pub status: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorReportConstraintsContract {
    pub default_level: String,
    pub allowed_levels: Vec<String>,
    pub message_max_length: u32,
    pub stack_trace_max_length: u32,
    pub path_max_length: u32,
    pub user_agent_max_length: u32,
    pub request_id_max_length: u32,
    pub ip_address_max_length: u32,
    pub context_must_be_object: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorReportPersistenceContract {
    pub source: String,
    pub method: Option<String>,
    pub status_code: Option<u16>,
    pub user_id_source: String,
    pub cleanup_owner: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorReportSuccessContract {
    pub status_code: u16,
    pub response: ErrorReportResponseContract,
    pub request_id_header: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ErrorReportContracts {
    pub create_request: ErrorReportCreateContract,
    pub default_create_request: ErrorReportCreateContract,
    pub success: ErrorReportSuccessContract,
    pub constraints: ErrorReportConstraintsContract,
    pub persistence: ErrorReportPersistenceContract,
    pub stop_line: String,
}

pub fn error_report_contracts() -> ErrorReportContracts {
    ErrorReportContracts {
        create_request: ErrorReportCreateContract {
            level: "warning".to_string(),
            message: "frontend failure".to_string(),
            stack_trace: Some("Error: boom\n    at ChatInput".to_string()),
            path: Some("/chat".to_string()),
            context: Some(json!({"component": "ChatInput", "action": "send"})),
        },
        default_create_request: ErrorReportCreateContract {
            level: "error".to_string(),
            message: "frontend failure".to_string(),
            stack_trace: None,
            path: None,
            context: None,
        },
        success: ErrorReportSuccessContract {
            status_code: 201,
            response: ErrorReportResponseContract {
                status: "reported".to_string(),
            },
            request_id_header: "x-request-id".to_string(),
        },
        constraints: ErrorReportConstraintsContract {
            default_level: "error".to_string(),
            allowed_levels: vec![
                "debug".to_string(),
                "info".to_string(),
                "warning".to_string(),
                "error".to_string(),
                "critical".to_string(),
            ],
            message_max_length: 2_000,
            stack_trace_max_length: 10_000,
            path_max_length: 500,
            user_agent_max_length: 500,
            request_id_max_length: 36,
            ip_address_max_length: 45,
            context_must_be_object: true,
        },
        persistence: ErrorReportPersistenceContract {
            source: "frontend".to_string(),
            method: None,
            status_code: None,
            user_id_source: "authenticated user".to_string(),
            cleanup_owner: "Rust maintenance-worker cleanup runtime owns cleanup; Python cleanup_error_logs_task remains compatibility/reference only and is not a mounted public error-report rollback route target".to_string(),
        },
        stop_line: "Error-report contracts document the Rust-owned exact frontend create route-family only: they do not migrate long-tail admin error-log CRUD, broad /api cutover, runtime/scheduler handoff outside maintenance cleanup, or Python retirement. Python cleanup_error_logs_task remains compatibility/reference only; it is not a mounted public error-report rollback route target.".to_string(),
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{ErrorReportContracts, error_report_contracts};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn error_report_contracts_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("error_report_contracts.json"))
            .expect("fixture should exist");
        let contracts: ErrorReportContracts =
            serde_json::from_str(&raw).expect("fixture should be valid json");

        assert_eq!(error_report_contracts(), contracts);
    }

    #[test]
    fn error_report_contracts_lock_frontend_create_constraints() {
        let contracts = error_report_contracts();
        assert_eq!(contracts.constraints.default_level, "error");
        assert_eq!(contracts.constraints.message_max_length, 2_000);
        assert_eq!(contracts.constraints.stack_trace_max_length, 10_000);
        assert_eq!(contracts.constraints.path_max_length, 500);
        assert!(contracts.constraints.context_must_be_object);
        assert_eq!(contracts.persistence.source, "frontend");
        assert_eq!(contracts.success.status_code, 201);
    }

    #[test]
    fn error_report_fixture_round_trips_as_json_object() {
        let raw = fs::read_to_string(fixture_path("error_report_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        assert!(
            json.is_object(),
            "error report contracts should stay object-shaped"
        );
    }
}
