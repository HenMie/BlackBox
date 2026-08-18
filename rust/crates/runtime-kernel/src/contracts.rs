use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AsyncJobStatus {
    Pending,
    Running,
    Completed,
    Failed,
    Cancelled,
}

impl AsyncJobStatus {
    pub const ALL: [Self; 5] = [
        Self::Pending,
        Self::Running,
        Self::Completed,
        Self::Failed,
        Self::Cancelled,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Pending => "pending",
            Self::Running => "running",
            Self::Completed => "completed",
            Self::Failed => "failed",
            Self::Cancelled => "cancelled",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ChatSseEventName {
    MessageStart,
    MemoryRecall,
    MemoryRetain,
    PromptInspect,
    ThinkingChunk,
    ContentChunk,
    ImageJob,
    TokenUsage,
    Error,
    Done,
}

impl ChatSseEventName {
    pub const ALL: [Self; 10] = [
        Self::MessageStart,
        Self::MemoryRecall,
        Self::MemoryRetain,
        Self::PromptInspect,
        Self::ThinkingChunk,
        Self::ContentChunk,
        Self::ImageJob,
        Self::TokenUsage,
        Self::Error,
        Self::Done,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::MessageStart => "message_start",
            Self::MemoryRecall => "memory_recall",
            Self::MemoryRetain => "memory_retain",
            Self::PromptInspect => "prompt_inspect",
            Self::ThinkingChunk => "thinking_chunk",
            Self::ContentChunk => "content_chunk",
            Self::ImageJob => "image_job",
            Self::TokenUsage => "token_usage",
            Self::Error => "error",
            Self::Done => "done",
        }
    }
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{AsyncJobStatus, ChatSseEventName};

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    #[test]
    fn async_job_statuses_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("async_job_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let expected: Vec<&str> = json["job_statuses"]
            .as_array()
            .expect("job_statuses should be an array")
            .iter()
            .map(|item| item.as_str().expect("status should be string"))
            .collect();
        let actual = AsyncJobStatus::ALL.map(AsyncJobStatus::as_str).to_vec();
        assert_eq!(actual, expected);
    }

    #[test]
    fn chat_sse_catalog_matches_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("chat_sse_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let expected: Vec<&str> = json["catalog"]
            .as_array()
            .expect("catalog should be an array")
            .iter()
            .map(|entry| {
                entry["event"]
                    .as_str()
                    .expect("catalog event should be a string")
            })
            .collect();
        let actual = ChatSseEventName::ALL.map(ChatSseEventName::as_str).to_vec();
        assert_eq!(actual, expected);
    }
}
