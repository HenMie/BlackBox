use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildControlPlaneMaterializeRequest {
    pub job: Option<MemoryRebuildControlPlaneJobContract>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildControlPlaneJobContract {
    pub job_id: String,
    pub status: String,
    pub mode: String,
    pub result: Value,
    pub error_message: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryRebuildControlPlaneResponseContract {
    pub job_id: String,
    pub status: String,
    pub mode: String,
    pub progress: Option<Value>,
    pub result: Option<Value>,
    pub error: Option<String>,
    pub created_at: String,
    pub updated_at: String,
}

pub fn sanitize_memory_rebuild_error(raw_error: Option<&str>) -> Option<String> {
    let raw = raw_error?.trim();
    if raw.is_empty() {
        return None;
    }

    let lowered = raw.to_ascii_lowercase();
    if lowered.contains("connection")
        || lowered.contains("timeout")
        || lowered.contains("unreachable")
    {
        return Some(
            "Embedding service connection failed. Please check your model preset configuration and try again."
                .to_string(),
        );
    }
    if lowered.contains("no model configured") {
        return Some(
            "No embedding model configured. Please set up an embedding model in settings."
                .to_string(),
        );
    }
    if lowered.contains("api key") || lowered.contains("401") || lowered.contains("403") {
        return Some("Embedding API authentication failed. Please check your API key.".to_string());
    }
    if lowered.contains("rate limit") || lowered.contains("429") {
        return Some(
            "Embedding API rate limit exceeded. Please wait a moment and try again.".to_string(),
        );
    }
    Some("Memory rebuild failed. Please try again or contact support.".to_string())
}

pub fn materialize_memory_rebuild_control_plane_response(
    job: Option<&MemoryRebuildControlPlaneJobContract>,
) -> Option<MemoryRebuildControlPlaneResponseContract> {
    let job = job?;
    let progress =
        if job.status == "running" && job.result.is_object() && job.result.get("stage").is_some() {
            Some(job.result.clone())
        } else {
            None
        };

    let result = if matches!(job.status.as_str(), "completed" | "failed" | "cancelled")
        && job.result.is_object()
    {
        Some(job.result.clone())
    } else {
        None
    };

    Some(MemoryRebuildControlPlaneResponseContract {
        job_id: job.job_id.clone(),
        status: job.status.clone(),
        mode: job.mode.clone(),
        progress,
        result,
        error: sanitize_memory_rebuild_error(job.error_message.as_deref()),
        created_at: job.created_at.clone(),
        updated_at: job.updated_at.clone(),
    })
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::{Value, json};

    use super::{
        MemoryRebuildControlPlaneJobContract, materialize_memory_rebuild_control_plane_response,
        sanitize_memory_rebuild_error,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn materialize_memory_rebuild_control_plane_response_matches_active_fixture() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_active_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        for case in json["cases"].as_array().expect("cases should be an array") {
            let job = case["job"].as_object().map(|_| {
                serde_json::from_value::<MemoryRebuildControlPlaneJobContract>(json!({
                    "job_id": "00000000-0000-0000-0000-000000000099",
                    "status": case["job"]["status"].clone(),
                    "mode": case["job"]["mode"].clone(),
                    "result": case["job"]["result"].clone(),
                    "error_message": case["job"]["error_message"].clone(),
                    "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-01T00:00:00Z",
                }))
                .expect("job fixture should deserialize")
            });

            let actual = serde_json::to_value(materialize_memory_rebuild_control_plane_response(
                job.as_ref(),
            ))
            .expect("response should serialize");
            assert_eq!(actual, case["expected_response"]);
        }
    }

    #[test]
    fn sanitize_memory_rebuild_error_matches_error_fixture() {
        let raw = fs::read_to_string(fixture_path(
            "async_job_memory_rebuild_error_contracts.json",
        ))
        .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        for case in json["cases"].as_array().expect("cases should be an array") {
            let actual = sanitize_memory_rebuild_error(case["raw_error"].as_str());
            assert_eq!(actual, case["expected_error"].as_str().map(str::to_string));
        }
    }
}
