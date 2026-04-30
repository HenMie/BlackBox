use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RestoreJobCloseoutPlan {
    pub job_status: String,
    pub job_result: Option<Value>,
    pub error_message: Option<String>,
}

pub fn plan_restore_job_closeout(result: Value) -> RestoreJobCloseoutPlan {
    if result.get("status").and_then(Value::as_str) == Some("ok") {
        return RestoreJobCloseoutPlan {
            job_status: "completed".to_string(),
            job_result: Some(result),
            error_message: None,
        };
    }

    let error_message = result
        .get("error")
        .and_then(Value::as_str)
        .unwrap_or_default()
        .chars()
        .take(500)
        .collect::<String>();

    RestoreJobCloseoutPlan {
        job_status: "failed".to_string(),
        job_result: None,
        error_message: Some(error_message),
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{RestoreJobCloseoutPlan, plan_restore_job_closeout};

    #[test]
    fn plan_restore_job_closeout_preserves_success_result() {
        let result = json!({
            "status": "ok",
            "message": "Restore completed successfully",
            "queued_rebuild_jobs": [{"character_id": "c", "job_id": "j"}],
        });

        assert_eq!(
            plan_restore_job_closeout(result.clone()),
            RestoreJobCloseoutPlan {
                job_status: "completed".to_string(),
                job_result: Some(result),
                error_message: None,
            }
        );
    }

    #[test]
    fn plan_restore_job_closeout_truncates_failed_error_message() {
        let long_error = "恢复失败".repeat(200);

        assert_eq!(
            plan_restore_job_closeout(json!({"status": "error", "error": long_error})),
            RestoreJobCloseoutPlan {
                job_status: "failed".to_string(),
                job_result: None,
                error_message: Some("恢复失败".repeat(125)),
            }
        );
    }

    #[test]
    fn plan_restore_job_closeout_uses_empty_failed_error_when_missing() {
        assert_eq!(
            plan_restore_job_closeout(json!({"status": "error"})),
            RestoreJobCloseoutPlan {
                job_status: "failed".to_string(),
                job_result: None,
                error_message: Some(String::new()),
            }
        );
    }
}
