use std::{collections::BTreeMap, fs, path::PathBuf};

use serde::Deserialize;
use serde_json::Value;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum ChatShadowError {
    #[error("fixture io failed: {0}")]
    Io(#[from] std::io::Error),
    #[error("fixture json failed: {0}")]
    Json(#[from] serde_json::Error),
    #[error("missing golden transcript: {0}")]
    MissingTranscript(String),
    #[error("missing payload contract: {0}")]
    MissingPayloadContract(String),
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct EventCatalogEntry {
    pub event: String,
    pub required_keys: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct MessageIndexExpectation {
    pub index: usize,
    pub subset: Value,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct StepExpectation {
    pub step: String,
    pub subset: Value,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct SectionExpectation {
    pub key: String,
    pub subset: Value,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Default)]
pub struct PayloadContractSpec {
    #[serde(default)]
    pub subset: Option<Value>,
    #[serde(default)]
    pub content_sequence: Vec<String>,
    #[serde(default)]
    pub step_expectations: Vec<StepExpectation>,
    #[serde(default)]
    pub section_expectations: Vec<SectionExpectation>,
    #[serde(default)]
    pub loaded_tables_all_of: Vec<String>,
    #[serde(default)]
    pub section_keys_all_of: Vec<String>,
    #[serde(default)]
    pub section_keys_none_of: Vec<String>,
    #[serde(default)]
    pub message_index_expectations: Vec<MessageIndexExpectation>,
    #[serde(default)]
    pub error_contains: Option<String>,
    #[serde(default)]
    pub statuses: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct ChatSseFixture {
    pub catalog: Vec<EventCatalogEntry>,
    pub golden_transcripts: BTreeMap<String, Vec<String>>,
    pub payload_contracts: BTreeMap<String, PayloadContractSpec>,
}

pub fn fixture_path(file_name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../backend/tests/fixtures/rust_parity")
        .join(file_name)
}

pub fn load_chat_sse_fixture() -> Result<ChatSseFixture, ChatShadowError> {
    let raw = fs::read_to_string(fixture_path("chat_sse_contracts.json"))?;
    Ok(serde_json::from_str(&raw)?)
}

pub fn catalog_events(fixture: &ChatSseFixture) -> Vec<&str> {
    fixture
        .catalog
        .iter()
        .map(|entry| entry.event.as_str())
        .collect()
}

pub fn transcript<'a>(
    fixture: &'a ChatSseFixture,
    name: &str,
) -> Result<&'a [String], ChatShadowError> {
    fixture
        .golden_transcripts
        .get(name)
        .map(Vec::as_slice)
        .ok_or_else(|| ChatShadowError::MissingTranscript(name.to_string()))
}

pub fn payload_contract<'a>(
    fixture: &'a ChatSseFixture,
    name: &str,
) -> Result<&'a PayloadContractSpec, ChatShadowError> {
    fixture
        .payload_contracts
        .get(name)
        .ok_or_else(|| ChatShadowError::MissingPayloadContract(name.to_string()))
}

#[cfg(test)]
mod tests {
    use blackbox_runtime_kernel::{ChatSseEventName, MemoryRecallStep};
    use serde_json::json;

    use super::{catalog_events, load_chat_sse_fixture, payload_contract, transcript};

    #[test]
    fn catalog_matches_runtime_kernel_event_vocabulary() {
        let fixture = load_chat_sse_fixture().expect("fixture should load");
        let actual = catalog_events(&fixture);
        let expected = ChatSseEventName::ALL.map(ChatSseEventName::as_str).to_vec();
        assert_eq!(actual, expected);
    }

    #[test]
    fn memory_recall_step_transcript_matches_runtime_kernel() {
        let fixture = load_chat_sse_fixture().expect("fixture should load");
        let actual: Vec<&str> = transcript(&fixture, "memory_recall_steps")
            .expect("recall transcript should exist")
            .iter()
            .map(String::as_str)
            .collect();
        let expected = MemoryRecallStep::ALL.map(MemoryRecallStep::as_str).to_vec();
        assert_eq!(actual, expected);
    }

    #[test]
    fn phase_2a_transcripts_exist_with_expected_shapes() {
        let fixture = load_chat_sse_fixture().expect("fixture should load");

        let basic: Vec<&str> = transcript(&fixture, "basic_text_reply")
            .expect("basic transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(
            basic,
            vec![
                "message_start",
                "prompt_inspect",
                "content_chunk",
                "token_usage",
                "done"
            ]
        );

        let error: Vec<&str> = transcript(&fixture, "error_reply")
            .expect("error transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(error, vec!["message_start", "error", "done"]);

        let image_job: Vec<&str> = transcript(&fixture, "image_job_reply")
            .expect("image job transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(
            image_job,
            vec![
                "message_start",
                "prompt_inspect",
                "content_chunk",
                "image_job",
                "image_job",
                "token_usage",
                "done",
            ]
        );

        let memory_update: Vec<&str> = transcript(&fixture, "memory_update_reply")
            .expect("memory update transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(
            memory_update,
            vec![
                "message_start",
                "prompt_inspect",
                "content_chunk",
                "memory_update",
                "token_usage",
                "done",
            ]
        );

        let thinking: Vec<&str> = transcript(&fixture, "thinking_reply")
            .expect("thinking transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(
            thinking,
            vec![
                "message_start",
                "prompt_inspect",
                "thinking_chunk",
                "content_chunk",
                "token_usage",
                "done",
            ]
        );

        let multi_content: Vec<&str> = transcript(&fixture, "multi_content_reply")
            .expect("multi content transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(
            multi_content,
            vec![
                "message_start",
                "prompt_inspect",
                "content_chunk",
                "content_chunk",
                "token_usage",
                "done",
            ]
        );

        let table_edit: Vec<&str> = transcript(&fixture, "table_edit_reply")
            .expect("table edit transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(
            table_edit,
            vec![
                "message_start",
                "prompt_inspect",
                "content_chunk",
                "token_usage",
                "table_edit_suggestion",
                "done",
            ]
        );

        let image_job_failed: Vec<&str> = transcript(&fixture, "image_job_failed_reply")
            .expect("image job failed transcript")
            .iter()
            .map(String::as_str)
            .collect();
        assert_eq!(
            image_job_failed,
            vec![
                "message_start",
                "prompt_inspect",
                "content_chunk",
                "image_job",
                "image_job",
                "token_usage",
                "done",
            ]
        );
    }

    #[test]
    fn payload_contracts_capture_phase_2a_invariants() {
        let fixture = load_chat_sse_fixture().expect("fixture should load");

        let message_start = payload_contract(&fixture, "message_start")
            .expect("message_start contract should exist");
        assert_eq!(message_start.subset, Some(json!({ "role": "assistant" })));

        let message_start_regeneration = payload_contract(&fixture, "message_start_regeneration")
            .expect("message_start regeneration contract should exist");
        assert_eq!(
            message_start_regeneration.subset,
            Some(json!({ "role": "assistant" }))
        );

        let memory_trigger = payload_contract(&fixture, "memory_trigger")
            .expect("memory_trigger contract should exist");
        assert_eq!(
            memory_trigger.subset,
            Some(json!({
                "tables_loaded": true,
                "vector_hit_count": 3,
                "vector_status": "ready",
                "query_rewritten": true,
            }))
        );
        assert_eq!(
            memory_trigger.loaded_tables_all_of,
            vec![
                "world_anchor",
                "mental_state",
                "characters",
                "chat_summaries",
                "events",
                "tasks",
            ]
        );

        let prompt_openai = payload_contract(&fixture, "prompt_inspect_openai")
            .expect("openai prompt contract should exist");
        assert_eq!(
            prompt_openai.subset,
            Some(json!({
                "model_info": {
                    "base_url": "https://api.openai.com/v1",
                    "token_estimate_mode": "exact_local",
                }
            }))
        );
        assert_eq!(prompt_openai.section_keys_all_of, vec!["template_messages"]);
        assert_eq!(prompt_openai.section_keys_none_of, vec!["chat_history"]);
        assert_eq!(prompt_openai.message_index_expectations.len(), 1);
        assert_eq!(
            prompt_openai.message_index_expectations[0].subset,
            json!({ "content": "current question" })
        );

        let prompt_compat = payload_contract(&fixture, "prompt_inspect_openai_compat")
            .expect("compat prompt contract should exist");
        assert_eq!(
            prompt_compat.subset,
            Some(json!({
                "model_info": {
                    "base_url": "https://compat.example/v1",
                    "token_estimate_mode": "exact_local",
                    "token_estimate_source": "tiktoken_openai_compat",
                    "token_estimate_reason": "encoding:o200k_base_openai_compat",
                }
            }))
        );

        let exact_usage = payload_contract(&fixture, "token_usage_exact_provider")
            .expect("exact token usage contract should exist");
        assert_eq!(
            exact_usage.subset,
            Some(json!({
                "provider": "fake",
                "model": "fake-model",
                "prompt_tokens": 12,
                "cache_write_prompt_tokens": 0,
                "cache_read_prompt_tokens": 0,
                "completion_tokens": 6,
                "total_tokens": 18,
                "estimated_cost": 0.0,
            }))
        );

        let estimated_usage = payload_contract(&fixture, "token_usage_estimated_fallback")
            .expect("estimated token usage contract should exist");
        assert_eq!(
            estimated_usage.subset,
            Some(json!({
                "provider": "fake",
                "model": "fake-model",
                "prompt_tokens": 0,
                "cache_write_prompt_tokens": 0,
                "cache_read_prompt_tokens": 0,
                "completion_tokens": 3,
                "total_tokens": 3,
                "estimated_cost": 0.0,
            }))
        );

        let error_payload = payload_contract(&fixture, "error_payload")
            .expect("error payload contract should exist");
        assert_eq!(
            error_payload.error_contains.as_deref(),
            Some("at least one non-empty user message")
        );

        let image_job =
            payload_contract(&fixture, "image_job").expect("image job contract should exist");
        assert_eq!(image_job.statuses, vec!["running", "completed"]);

        let memory_update = payload_contract(&fixture, "memory_update")
            .expect("memory update contract should exist");
        assert_eq!(memory_update.subset, Some(json!({ "status": "enqueued" })));

        let thinking_chunk = payload_contract(&fixture, "thinking_chunk")
            .expect("thinking chunk contract should exist");
        assert_eq!(thinking_chunk.subset, Some(json!({ "content": "step 1" })));

        let multi_content_chunks = payload_contract(&fixture, "multi_content_chunks")
            .expect("multi content contract should exist");
        assert_eq!(
            multi_content_chunks.subset, None,
            "multi content contract should encode sequence separately"
        );
        assert_eq!(
            multi_content_chunks.content_sequence,
            vec!["hello ".to_string(), "world".to_string()]
        );
        assert_eq!(
            multi_content_chunks.section_keys_all_of,
            Vec::<String>::new(),
            "multi content contract should stay payload-only"
        );

        let table_edit = payload_contract(&fixture, "table_edit_suggestion")
            .expect("table edit contract should exist");
        assert_eq!(
            table_edit.subset,
            Some(json!({
                "instructions": [
                    {
                        "op": "insert_row",
                        "table": "events",
                        "values": {"title": "Tea"},
                    }
                ]
            }))
        );

        let image_job_failed = payload_contract(&fixture, "image_job_failed")
            .expect("image job failed contract should exist");
        assert_eq!(
            image_job_failed.subset,
            Some(json!({ "error": "Image generation failed" }))
        );
        assert_eq!(image_job_failed.statuses, vec!["running", "failed"]);

        let memory_recall_progress_errors =
            payload_contract(&fixture, "memory_recall_progress_errors")
                .expect("memory recall progress error contract should exist");
        assert_eq!(memory_recall_progress_errors.step_expectations.len(), 3);
        assert_eq!(
            memory_recall_progress_errors.step_expectations[0].subset,
            json!({
                "status": "error",
                "detail": {"error": "RuntimeError"},
            })
        );
        assert_eq!(
            memory_recall_progress_errors.step_expectations[0].step,
            "query_rewrite"
        );

        let memory_recall_progress_done =
            payload_contract(&fixture, "memory_recall_progress_done_error")
                .expect("memory recall progress done contract should exist");
        assert_eq!(
            memory_recall_progress_done.subset,
            Some(json!({
                "step": "done",
                "status": "completed",
                "detail": {
                    "total_tables": 0,
                    "total_vectors": 0,
                    "chat_kept_count": 0,
                }
            }))
        );

        let memory_recall_progress_success =
            payload_contract(&fixture, "memory_recall_progress_success_details")
                .expect("memory recall progress success contract should exist");
        assert_eq!(memory_recall_progress_success.step_expectations.len(), 4);
        assert_eq!(
            memory_recall_progress_success.step_expectations[0].step,
            "structured_rerank"
        );
        assert_eq!(
            memory_recall_progress_success.step_expectations[0].subset,
            json!({
                "status": "completed",
                "detail": {
                    "candidate_counts": {
                        "characters": 2,
                        "events": 1,
                        "tasks": 1,
                    },
                    "kept_counts": {
                        "characters": 2,
                        "events": 1,
                        "tasks": 1,
                    },
                    "total_kept": 4,
                }
            })
        );
        assert_eq!(
            memory_recall_progress_success.step_expectations[1].step,
            "chat_rerank"
        );
        assert_eq!(
            memory_recall_progress_success.step_expectations[1].subset,
            json!({
                "status": "completed",
                "detail": {
                    "candidate_count": 3,
                    "kept_count": 3,
                }
            })
        );
        assert_eq!(
            memory_recall_progress_success.step_expectations[2].step,
            "chunk_context"
        );
        assert_eq!(
            memory_recall_progress_success.step_expectations[2].subset,
            json!({
                "status": "completed",
                "detail": {
                    "summary_count": 2,
                }
            })
        );
        assert_eq!(
            memory_recall_progress_success.step_expectations[3].step,
            "recent_summary"
        );
        assert_eq!(
            memory_recall_progress_success.step_expectations[3].subset,
            json!({
                "status": "completed",
                "detail": {
                    "summary_count": 2,
                }
            })
        );

        let memory_recall_progress_done_success =
            payload_contract(&fixture, "memory_recall_progress_done_success")
                .expect("memory recall progress done success contract should exist");
        assert_eq!(
            memory_recall_progress_done_success.subset,
            Some(json!({
                "step": "done",
                "status": "completed",
                "detail": {
                    "total_tables": 6,
                    "total_vectors": 3,
                    "chat_kept_count": 3,
                }
            }))
        );

        let prompt_template_section =
            payload_contract(&fixture, "prompt_inspect_openai_template_section")
                .expect("prompt template section contract should exist");
        assert_eq!(prompt_template_section.section_expectations.len(), 1);
        assert_eq!(
            prompt_template_section.section_expectations[0].key,
            "template_messages"
        );
        assert_eq!(
            prompt_template_section.section_expectations[0].subset,
            json!({"message_count": 2})
        );

        let prompt_token_metadata =
            payload_contract(&fixture, "prompt_inspect_openai_token_metadata")
                .expect("prompt token metadata contract should exist");
        assert_eq!(
            prompt_token_metadata.subset,
            Some(json!({
                "model_info": {
                    "provider": "openai",
                    "model": "gpt-4o",
                    "base_url": "https://api.openai.com/v1",
                    "token_estimate_mode": "exact_local",
                    "token_estimate_source": "tiktoken",
                    "token_estimate_reason": "encoding:o200k_base",
                },
                "total_token_estimate": 3,
            }))
        );
        assert_eq!(prompt_token_metadata.section_expectations.len(), 2);
        assert_eq!(
            prompt_token_metadata.section_expectations[0],
            super::SectionExpectation {
                key: "system_prompt".to_string(),
                subset: json!({
                    "char_count": 7,
                    "token_estimate": 1,
                }),
            }
        );
        assert_eq!(
            prompt_token_metadata.section_expectations[1],
            super::SectionExpectation {
                key: "template_messages".to_string(),
                subset: json!({
                    "char_count": 40,
                    "token_estimate": 9,
                    "message_count": 2,
                }),
            }
        );
        assert_eq!(prompt_token_metadata.message_index_expectations.len(), 2);
        assert_eq!(
            prompt_token_metadata.message_index_expectations[0].subset,
            json!({
                "role": "system",
                "token_estimate": 1,
            })
        );
        assert_eq!(
            prompt_token_metadata.message_index_expectations[1].subset,
            json!({
                "role": "user",
                "token_estimate": 2,
            })
        );

        let prompt_memory_sections = payload_contract(&fixture, "prompt_inspect_memory_sections")
            .expect("prompt memory sections contract should exist");
        assert_eq!(
            prompt_memory_sections.section_keys_all_of,
            vec![
                "memory_structured_hits".to_string(),
                "memory_chat_hits".to_string(),
                "template_messages".to_string(),
            ]
        );
        assert_eq!(prompt_memory_sections.section_expectations.len(), 2);
        assert_eq!(
            prompt_memory_sections.section_expectations[0],
            super::SectionExpectation {
                key: "memory_structured_hits".to_string(),
                subset: json!({
                    "content": "structured context",
                    "char_count": 18,
                    "token_estimate": 2,
                }),
            }
        );
        assert_eq!(
            prompt_memory_sections.section_expectations[1],
            super::SectionExpectation {
                key: "memory_chat_hits".to_string(),
                subset: json!({
                    "content": "[Related Memories]\n- chunk 1\n- chunk 2\n\n[Chat History Summary]\nrecent summary",
                    "char_count": 77,
                    "token_estimate": 21,
                }),
            }
        );

        let image_job_success = payload_contract(&fixture, "image_job_success")
            .expect("image job success contract should exist");
        assert_eq!(
            image_job_success.subset,
            Some(json!({
                "asset_id": "asset-1",
                "image_url": "/storage/asset-1.png",
            }))
        );
    }
}
