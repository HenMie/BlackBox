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
    MemoryRecallProgress,
    MemoryTrigger,
    PromptInspect,
    ThinkingChunk,
    ContentChunk,
    ImageJob,
    MemoryUpdate,
    TokenUsage,
    TableEditSuggestion,
    Error,
    Done,
}

impl ChatSseEventName {
    pub const ALL: [Self; 12] = [
        Self::MessageStart,
        Self::MemoryRecallProgress,
        Self::MemoryTrigger,
        Self::PromptInspect,
        Self::ThinkingChunk,
        Self::ContentChunk,
        Self::ImageJob,
        Self::MemoryUpdate,
        Self::TokenUsage,
        Self::TableEditSuggestion,
        Self::Error,
        Self::Done,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::MessageStart => "message_start",
            Self::MemoryRecallProgress => "memory_recall_progress",
            Self::MemoryTrigger => "memory_trigger",
            Self::PromptInspect => "prompt_inspect",
            Self::ThinkingChunk => "thinking_chunk",
            Self::ContentChunk => "content_chunk",
            Self::ImageJob => "image_job",
            Self::MemoryUpdate => "memory_update",
            Self::TokenUsage => "token_usage",
            Self::TableEditSuggestion => "table_edit_suggestion",
            Self::Error => "error",
            Self::Done => "done",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MemoryRecallStep {
    QueryRewrite,
    Embedding,
    StructuredRetrieval,
    VectorRetrieval,
    StructuredRerank,
    ChatRerank,
    ChunkContext,
    RecentSummary,
    Done,
}

impl MemoryRecallStep {
    pub const ALL: [Self; 9] = [
        Self::QueryRewrite,
        Self::Embedding,
        Self::StructuredRetrieval,
        Self::VectorRetrieval,
        Self::StructuredRerank,
        Self::ChatRerank,
        Self::ChunkContext,
        Self::RecentSummary,
        Self::Done,
    ];

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::QueryRewrite => "query_rewrite",
            Self::Embedding => "embedding",
            Self::StructuredRetrieval => "structured_retrieval",
            Self::VectorRetrieval => "vector_retrieval",
            Self::StructuredRerank => "structured_rerank",
            Self::ChatRerank => "chat_rerank",
            Self::ChunkContext => "chunk_context",
            Self::RecentSummary => "recent_summary",
            Self::Done => "done",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct MemoryRetrieveCase {
    pub top_k: u32,
    pub max_distance: f32,
    pub source_type: Option<&'static str>,
    pub requires_user_profile_filter: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct MemoryRetrieveContract {
    pub required_filters: [&'static str; 2],
    pub format_prefix: &'static str,
}

pub const MEMORY_RETRIEVE_CONTRACT: MemoryRetrieveContract = MemoryRetrieveContract {
    required_filters: ["user_id", "character_id"],
    format_prefix: "- ",
};

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        AsyncJobStatus, ChatSseEventName, MEMORY_RETRIEVE_CONTRACT, MemoryRecallStep,
    };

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

    #[test]
    fn memory_recall_steps_match_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("chat_sse_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");
        let expected: Vec<&str> = json["golden_transcripts"]["memory_recall_steps"]
            .as_array()
            .expect("memory_recall_steps should be an array")
            .iter()
            .map(|item| item.as_str().expect("step should be string"))
            .collect();
        let actual = MemoryRecallStep::ALL.map(MemoryRecallStep::as_str).to_vec();
        assert_eq!(actual, expected);
    }

    #[test]
    fn memory_retrieve_contract_matches_shared_truth_source() {
        let raw = fs::read_to_string(fixture_path("memory_retrieve_contracts.json"))
            .expect("fixture should exist");
        let json: Value = serde_json::from_str(&raw).expect("fixture should be valid json");

        let expected_filters: Vec<&str> = json["required_filters"]
            .as_array()
            .expect("required_filters should be an array")
            .iter()
            .map(|item| item.as_str().expect("filter should be string"))
            .collect();
        let actual_filters = MEMORY_RETRIEVE_CONTRACT.required_filters.to_vec();
        assert_eq!(actual_filters, expected_filters);

        let expected_prefix = json["format_prefix"]
            .as_str()
            .expect("format_prefix should be a string");
        assert_eq!(MEMORY_RETRIEVE_CONTRACT.format_prefix, expected_prefix);

        let cases = json["cases"].as_array().expect("cases should be an array");
        assert_eq!(cases.len(), 2, "expected current shared fixture case count");

        let first = &cases[0];
        assert_eq!(
            first["source_type"].as_str(),
            Some("chat"),
            "first memory retrieve case should pin chat source_type"
        );
        assert!(
            first["requires_user_profile_filter"]
                .as_bool()
                .expect("requires_user_profile_filter should be bool"),
            "first memory retrieve case should require user_profile filter"
        );
    }
}
