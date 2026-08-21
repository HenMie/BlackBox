use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionQueuedRebuildJob {
    pub character_id: String,
    pub job_id: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionCloseoutResult {
    pub user_id: String,
    pub job_id: String,
    pub filename: String,
    pub status: String,
    pub staged_upload_files: Vec<String>,
    pub queued_rebuild_jobs: Vec<RestoreExecutionQueuedRebuildJob>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestoreExecutionEffectsPacket {
    pub user_id: String,
    pub job_id: String,
    pub filename: String,
    pub status: String,
    pub staged_upload_files: Vec<String>,
    pub replaced_existing_uploads: bool,
    pub queued_rebuild_jobs: Vec<RestoreExecutionQueuedRebuildJob>,
    pub warnings: Vec<String>,
    pub error: Option<String>,
    pub closeout_result: RestoreExecutionCloseoutResult,
    pub closeout_error_message: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RestoreJobCloseoutPlan {
    pub job_status: String,
    pub job_result: Option<Value>,
    pub error_message: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RestoreRuntimeCloseoutPlan {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub user_id: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub job_id: Option<String>,
    pub user_status_during_execution: String,
    pub user_status_after_closeout: String,
    pub job_closeout: RestoreJobCloseoutPlan,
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

pub fn plan_restore_runtime_closeout(result: Value) -> RestoreRuntimeCloseoutPlan {
    RestoreRuntimeCloseoutPlan {
        user_id: None,
        job_id: None,
        user_status_during_execution: "restoring".to_string(),
        user_status_after_closeout: "active".to_string(),
        job_closeout: plan_restore_job_closeout(result),
    }
}

pub fn plan_restore_runtime_closeout_for_task(
    user_id: impl Into<String>,
    job_id: impl Into<String>,
    result: Value,
) -> RestoreRuntimeCloseoutPlan {
    RestoreRuntimeCloseoutPlan {
        user_id: Some(user_id.into()),
        job_id: Some(job_id.into()),
        ..plan_restore_runtime_closeout(result)
    }
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::{
        RestoreJobCloseoutPlan, RestoreRuntimeCloseoutPlan, plan_restore_job_closeout,
        plan_restore_runtime_closeout, plan_restore_runtime_closeout_for_task,
    };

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

    #[test]
    fn plan_restore_runtime_closeout_previews_success_user_status_reset() {
        let result = json!({
            "status": "ok",
            "message": "Restore completed successfully",
        });

        assert_eq!(
            plan_restore_runtime_closeout(result.clone()),
            RestoreRuntimeCloseoutPlan {
                user_id: None,
                job_id: None,
                user_status_during_execution: "restoring".to_string(),
                user_status_after_closeout: "active".to_string(),
                job_closeout: RestoreJobCloseoutPlan {
                    job_status: "completed".to_string(),
                    job_result: Some(result),
                    error_message: None,
                },
            }
        );
    }

    #[test]
    fn plan_restore_runtime_closeout_previews_failed_user_status_reset() {
        assert_eq!(
            plan_restore_runtime_closeout(json!({"status": "error", "error": "restore exploded"})),
            RestoreRuntimeCloseoutPlan {
                user_id: None,
                job_id: None,
                user_status_during_execution: "restoring".to_string(),
                user_status_after_closeout: "active".to_string(),
                job_closeout: RestoreJobCloseoutPlan {
                    job_status: "failed".to_string(),
                    job_result: None,
                    error_message: Some("restore exploded".to_string()),
                },
            }
        );
    }

    #[test]
    fn plan_restore_runtime_closeout_for_task_echoes_restore_task_identity() {
        assert_eq!(
            plan_restore_runtime_closeout_for_task(
                "00000000-0000-0000-0000-000000000111",
                "00000000-0000-0000-0000-000000000222",
                json!({"status": "ok", "message": "Restore completed successfully"}),
            ),
            RestoreRuntimeCloseoutPlan {
                user_id: Some("00000000-0000-0000-0000-000000000111".to_string()),
                job_id: Some("00000000-0000-0000-0000-000000000222".to_string()),
                user_status_during_execution: "restoring".to_string(),
                user_status_after_closeout: "active".to_string(),
                job_closeout: RestoreJobCloseoutPlan {
                    job_status: "completed".to_string(),
                    job_result: Some(json!({
                        "status": "ok",
                        "message": "Restore completed successfully"
                    })),
                    error_message: None,
                },
            }
        );
    }
}
