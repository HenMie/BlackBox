pub mod writeback_chunking;

use blackbox_runtime_kernel::{DomainError, MEMORY_RETRIEVE_CONTRACT};
pub use writeback_chunking::{
    WritebackChunkMetadata, WritebackMessageInput, WritebackTextChunk, WritebackVectorRecordPlan,
    build_writeback_vector_record_plans, chunk_messages_by_turns,
};

#[derive(Debug, Clone, PartialEq)]
pub struct RetrieveRequest<'a> {
    pub top_k: u32,
    pub max_distance: f32,
    pub source_type: Option<&'a str>,
    pub has_user_profile_filter: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct RetrieveQuerySpec<'a> {
    pub required_filters: [&'static str; 2],
    pub limit: u32,
    pub max_distance: Option<f32>,
    pub source_type: Option<&'a str>,
    pub has_user_profile_filter: bool,
    pub distance_operator: Option<&'static str>,
    pub orders_by_distance_ascending: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StructuredRecallLimits {
    pub characters: u32,
    pub events: u32,
    pub tasks: u32,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ChatRecallConfigInput {
    pub chat_recall_k: u32,
    pub vector_max_distance: f32,
    pub characters_recall_k: u32,
    pub events_recall_k: u32,
    pub tasks_recall_k: u32,
    pub conversation_has_user_profile_id: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ChatRecallMappingSpec<'a> {
    pub structured_limits: StructuredRecallLimits,
    pub structured_max_distance: f32,
    pub retrieve_request: RetrieveRequest<'a>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct MemoryRecallConfigInput {
    pub vector_top_k: Option<u32>,
    pub structured_top_k: Option<u32>,
    pub summary_skip_turns: Option<u32>,
    pub summary_load_turns: Option<u32>,
    pub characters_recall_k: Option<u32>,
    pub events_recall_k: Option<u32>,
    pub tasks_recall_k: Option<u32>,
    pub characters_keep_k: Option<u32>,
    pub events_keep_k: Option<u32>,
    pub tasks_keep_k: Option<u32>,
    pub chat_recall_k: Option<u32>,
    pub chat_keep_k: Option<u32>,
    pub recent_summary_skip_turns: Option<u32>,
    pub recent_summary_load_turns: Option<u32>,
    pub recent_summary_keep_k: Option<u32>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NormalizedMemoryRecallConfig {
    pub characters_recall_k: u32,
    pub events_recall_k: u32,
    pub tasks_recall_k: u32,
    pub characters_keep_k: u32,
    pub events_keep_k: u32,
    pub tasks_keep_k: u32,
    pub chat_recall_k: u32,
    pub chat_keep_k: u32,
    pub recent_summary_skip_turns: u32,
    pub recent_summary_load_turns: u32,
    pub recent_summary_keep_k: u32,
}

const DEFAULT_CHARACTERS_RECALL_K: u32 = 8;
const DEFAULT_EVENTS_RECALL_K: u32 = 12;
const DEFAULT_TASKS_RECALL_K: u32 = 8;
const DEFAULT_CHARACTERS_KEEP_K: u32 = 4;
const DEFAULT_EVENTS_KEEP_K: u32 = 7;
const DEFAULT_TASKS_KEEP_K: u32 = 4;
const DEFAULT_CHAT_RECALL_K: u32 = 10;
const DEFAULT_CHAT_KEEP_K: u32 = 5;
const DEFAULT_RECENT_SUMMARY_SKIP_TURNS: u32 = 10;
const DEFAULT_RECENT_SUMMARY_LOAD_TURNS: u32 = 12;
const DEFAULT_RECENT_SUMMARY_KEEP_K: u32 = 6;

pub fn build_retrieve_query_spec<'a>(
    request: &RetrieveRequest<'a>,
) -> Result<RetrieveQuerySpec<'a>, DomainError> {
    if request.top_k == 0 {
        return Err(DomainError::InvalidInput(
            "top_k must be greater than zero".to_string(),
        ));
    }

    let normalized_source_type = request.source_type.filter(|value| !value.is_empty());

    Ok(RetrieveQuerySpec {
        required_filters: MEMORY_RETRIEVE_CONTRACT.required_filters,
        limit: request.top_k,
        max_distance: (request.max_distance < 1.0).then_some(request.max_distance),
        source_type: normalized_source_type,
        has_user_profile_filter: request.has_user_profile_filter,
        distance_operator: (request.max_distance < 1.0)
            .then_some(MEMORY_RETRIEVE_CONTRACT.distance_operator),
        orders_by_distance_ascending: MEMORY_RETRIEVE_CONTRACT.orders_by_distance_ascending,
    })
}

pub fn build_chat_recall_mapping_spec(
    input: &ChatRecallConfigInput,
) -> ChatRecallMappingSpec<'static> {
    ChatRecallMappingSpec {
        structured_limits: StructuredRecallLimits {
            characters: input.characters_recall_k,
            events: input.events_recall_k,
            tasks: input.tasks_recall_k,
        },
        structured_max_distance: input.vector_max_distance,
        retrieve_request: RetrieveRequest {
            top_k: input.chat_recall_k,
            max_distance: input.vector_max_distance,
            source_type: Some(MEMORY_RETRIEVE_CONTRACT.chat_retrieve_source_type),
            has_user_profile_filter: input.conversation_has_user_profile_id,
        },
    }
}

pub fn normalize_memory_recall_config(
    input: Option<&MemoryRecallConfigInput>,
) -> Result<NormalizedMemoryRecallConfig, DomainError> {
    let normalized = NormalizedMemoryRecallConfig {
        characters_recall_k: input
            .and_then(|value| value.characters_recall_k)
            .or(input.and_then(|value| value.structured_top_k))
            .unwrap_or(DEFAULT_CHARACTERS_RECALL_K),
        events_recall_k: input
            .and_then(|value| value.events_recall_k)
            .or(input.and_then(|value| value.structured_top_k))
            .unwrap_or(DEFAULT_EVENTS_RECALL_K),
        tasks_recall_k: input
            .and_then(|value| value.tasks_recall_k)
            .or(input.and_then(|value| value.structured_top_k))
            .unwrap_or(DEFAULT_TASKS_RECALL_K),
        characters_keep_k: input
            .and_then(|value| value.characters_keep_k)
            .unwrap_or(DEFAULT_CHARACTERS_KEEP_K),
        events_keep_k: input
            .and_then(|value| value.events_keep_k)
            .unwrap_or(DEFAULT_EVENTS_KEEP_K),
        tasks_keep_k: input
            .and_then(|value| value.tasks_keep_k)
            .unwrap_or(DEFAULT_TASKS_KEEP_K),
        chat_recall_k: input
            .and_then(|value| value.chat_recall_k)
            .or(input.and_then(|value| value.vector_top_k))
            .unwrap_or(DEFAULT_CHAT_RECALL_K),
        chat_keep_k: input
            .and_then(|value| value.chat_keep_k)
            .unwrap_or(DEFAULT_CHAT_KEEP_K),
        recent_summary_skip_turns: input
            .and_then(|value| value.recent_summary_skip_turns)
            .or(input.and_then(|value| value.summary_skip_turns))
            .unwrap_or(DEFAULT_RECENT_SUMMARY_SKIP_TURNS),
        recent_summary_load_turns: input
            .and_then(|value| value.recent_summary_load_turns)
            .or(input.and_then(|value| value.summary_load_turns))
            .unwrap_or(DEFAULT_RECENT_SUMMARY_LOAD_TURNS),
        recent_summary_keep_k: input
            .and_then(|value| value.recent_summary_keep_k)
            .unwrap_or(DEFAULT_RECENT_SUMMARY_KEEP_K),
    };

    validate_memory_recall_relationships(&normalized)?;
    Ok(normalized)
}

fn validate_memory_recall_relationships(
    normalized: &NormalizedMemoryRecallConfig,
) -> Result<(), DomainError> {
    let per_table_limits = [
        (
            "characters",
            normalized.characters_keep_k,
            normalized.characters_recall_k,
        ),
        (
            "events",
            normalized.events_keep_k,
            normalized.events_recall_k,
        ),
        ("tasks", normalized.tasks_keep_k, normalized.tasks_recall_k),
    ];

    for (label, keep_k, recall_k) in per_table_limits {
        if keep_k > recall_k {
            return Err(DomainError::InvalidInput(format!(
                "{label}_keep_k cannot exceed {label}_recall_k"
            )));
        }
    }
    if normalized.chat_keep_k > normalized.chat_recall_k {
        return Err(DomainError::InvalidInput(
            "chat_keep_k cannot exceed chat_recall_k".to_string(),
        ));
    }
    if normalized.recent_summary_keep_k > normalized.recent_summary_load_turns {
        return Err(DomainError::InvalidInput(
            "recent_summary_keep_k cannot exceed recent_summary_load_turns".to_string(),
        ));
    }
    Ok(())
}

pub fn format_retrieved_context<T: AsRef<str>>(chunks: &[T]) -> String {
    chunks
        .iter()
        .map(|chunk| {
            format!(
                "{}{}",
                MEMORY_RETRIEVE_CONTRACT.format_prefix,
                chunk.as_ref()
            )
        })
        .collect::<Vec<_>>()
        .join("\n")
}

#[cfg(test)]
mod tests {
    use std::{fs, path::PathBuf};

    use serde_json::Value;

    use super::{
        ChatRecallConfigInput, MEMORY_RETRIEVE_CONTRACT, MemoryRecallConfigInput,
        NormalizedMemoryRecallConfig, RetrieveRequest, build_chat_recall_mapping_spec,
        build_retrieve_query_spec, format_retrieved_context, normalize_memory_recall_config,
    };

    fn fixture_path(file_name: &str) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../../backend/tests/fixtures/rust_parity")
            .join(file_name)
    }

    fn fixture_json(file_name: &str) -> Value {
        let raw = fs::read_to_string(fixture_path(file_name)).expect("fixture should exist");
        serde_json::from_str(&raw).expect("fixture should be valid json")
    }

    fn case_bool(case: &Value, key: &str) -> bool {
        case[key].as_bool().expect("case bool field should be bool")
    }

    fn case_u32(case: &Value, key: &str) -> u32 {
        case[key]
            .as_u64()
            .expect("case integer field should be integer") as u32
    }

    fn expected_source_type(case: &Value) -> Option<&str> {
        case_bool(case, "expects_source_type_filter").then(|| {
            case["source_type"]
                .as_str()
                .expect("source_type should be string")
        })
    }

    fn recall_mapping_case(json: &Value) -> &Value {
        &json["chat_recall_mapping"]["case"]
    }

    fn optional_u32(value: &Value, key: &str) -> Option<u32> {
        value
            .get(key)
            .and_then(Value::as_u64)
            .map(|value| value as u32)
    }

    fn recall_config_input(value: &Value) -> Option<MemoryRecallConfigInput> {
        if value.is_null() {
            return None;
        }

        Some(MemoryRecallConfigInput {
            vector_top_k: optional_u32(value, "vector_top_k"),
            structured_top_k: optional_u32(value, "structured_top_k"),
            summary_skip_turns: optional_u32(value, "summary_skip_turns"),
            summary_load_turns: optional_u32(value, "summary_load_turns"),
            characters_recall_k: optional_u32(value, "characters_recall_k"),
            events_recall_k: optional_u32(value, "events_recall_k"),
            tasks_recall_k: optional_u32(value, "tasks_recall_k"),
            characters_keep_k: optional_u32(value, "characters_keep_k"),
            events_keep_k: optional_u32(value, "events_keep_k"),
            tasks_keep_k: optional_u32(value, "tasks_keep_k"),
            chat_recall_k: optional_u32(value, "chat_recall_k"),
            chat_keep_k: optional_u32(value, "chat_keep_k"),
            recent_summary_skip_turns: optional_u32(value, "recent_summary_skip_turns"),
            recent_summary_load_turns: optional_u32(value, "recent_summary_load_turns"),
            recent_summary_keep_k: optional_u32(value, "recent_summary_keep_k"),
        })
    }

    fn assert_normalized_config(normalized: &NormalizedMemoryRecallConfig, expected: &Value) {
        assert_eq!(
            normalized.characters_recall_k,
            case_u32(expected, "characters_recall_k")
        );
        assert_eq!(
            normalized.events_recall_k,
            case_u32(expected, "events_recall_k")
        );
        assert_eq!(
            normalized.tasks_recall_k,
            case_u32(expected, "tasks_recall_k")
        );
        assert_eq!(
            normalized.characters_keep_k,
            case_u32(expected, "characters_keep_k")
        );
        assert_eq!(
            normalized.events_keep_k,
            case_u32(expected, "events_keep_k")
        );
        assert_eq!(normalized.tasks_keep_k, case_u32(expected, "tasks_keep_k"));
        assert_eq!(
            normalized.chat_recall_k,
            case_u32(expected, "chat_recall_k")
        );
        assert_eq!(normalized.chat_keep_k, case_u32(expected, "chat_keep_k"));
        assert_eq!(
            normalized.recent_summary_skip_turns,
            case_u32(expected, "recent_summary_skip_turns")
        );
        assert_eq!(
            normalized.recent_summary_load_turns,
            case_u32(expected, "recent_summary_load_turns")
        );
        assert_eq!(
            normalized.recent_summary_keep_k,
            case_u32(expected, "recent_summary_keep_k")
        );
    }

    #[test]
    fn query_spec_matches_shared_truth_source_cases() {
        let json = fixture_json("memory_retrieve_contracts.json");

        for case in json["cases"].as_array().expect("cases should be array") {
            let request = RetrieveRequest {
                top_k: case_u32(case, "top_k"),
                max_distance: case["max_distance"]
                    .as_f64()
                    .expect("max_distance should be number") as f32,
                source_type: case["source_type"].as_str(),
                has_user_profile_filter: case_bool(case, "requires_user_profile_filter"),
            };
            let spec = build_retrieve_query_spec(&request).expect("spec should build");

            assert_eq!(spec.required_filters, ["user_id", "character_id"]);
            assert_eq!(spec.limit, case_u32(case, "expects_limit"));
            assert_eq!(spec.source_type, expected_source_type(case));
            assert_eq!(
                spec.has_user_profile_filter,
                case_bool(case, "expects_user_profile_filter")
            );
            assert_eq!(
                spec.orders_by_distance_ascending,
                case_bool(case, "expects_order_by_distance")
            );
            if case_bool(case, "expects_distance_filter") {
                assert_eq!(
                    spec.distance_operator,
                    Some(MEMORY_RETRIEVE_CONTRACT.distance_operator)
                );
                assert_eq!(spec.max_distance, Some(request.max_distance));
            } else {
                assert_eq!(spec.distance_operator, None);
                assert_eq!(spec.max_distance, None);
            }
        }
    }

    #[test]
    fn retrieved_context_format_matches_shared_prefix() {
        let rendered = format_retrieved_context(&["alpha", "beta"]);
        assert_eq!(rendered, "- alpha\n- beta");
    }

    #[test]
    fn chat_recall_mapping_matches_shared_truth_source() {
        let json = fixture_json("memory_retrieve_contracts.json");
        let case = recall_mapping_case(&json);
        let recall_config = &case["recall_config"];
        let expected_structured_limits = &case["expected_structured_limits"];
        let expected_retrieve = &case["expected_retrieve"];

        let input = ChatRecallConfigInput {
            chat_recall_k: case_u32(recall_config, "chat_recall_k"),
            vector_max_distance: recall_config["vector_max_distance"]
                .as_f64()
                .expect("vector_max_distance should be number")
                as f32,
            characters_recall_k: case_u32(recall_config, "characters_recall_k"),
            events_recall_k: case_u32(recall_config, "events_recall_k"),
            tasks_recall_k: case_u32(recall_config, "tasks_recall_k"),
            conversation_has_user_profile_id: case["conversation_has_user_profile_id"]
                .as_bool()
                .expect("conversation_has_user_profile_id should be bool"),
        };
        let spec = build_chat_recall_mapping_spec(&input);

        assert_eq!(
            spec.structured_limits.characters,
            case_u32(expected_structured_limits, "characters")
        );
        assert_eq!(
            spec.structured_limits.events,
            case_u32(expected_structured_limits, "events")
        );
        assert_eq!(
            spec.structured_limits.tasks,
            case_u32(expected_structured_limits, "tasks")
        );
        assert_eq!(
            spec.structured_max_distance,
            case["expected_structured_max_distance"]
                .as_f64()
                .expect("expected_structured_max_distance should be number") as f32
        );
        assert_eq!(
            spec.retrieve_request.top_k,
            case_u32(expected_retrieve, "top_k")
        );
        assert_eq!(
            spec.retrieve_request.max_distance,
            expected_retrieve["max_distance"]
                .as_f64()
                .expect("expected retrieve max_distance should be number") as f32
        );
        assert_eq!(
            spec.retrieve_request.source_type,
            Some(MEMORY_RETRIEVE_CONTRACT.chat_retrieve_source_type)
        );
        assert_eq!(
            spec.retrieve_request.has_user_profile_filter,
            expected_retrieve["passes_conversation_user_profile_id"]
                .as_bool()
                .expect("passes_conversation_user_profile_id should be bool")
        );
    }

    #[test]
    fn memory_recall_config_normalization_matches_shared_truth_source() {
        let json = fixture_json("memory_recall_config_contracts.json");

        for case in json["normalization_cases"]
            .as_array()
            .expect("normalization_cases should be an array")
        {
            let input = recall_config_input(&case["input"]);
            let normalized =
                normalize_memory_recall_config(input.as_ref()).expect("normalization should work");
            assert_normalized_config(&normalized, &case["expected"]);
        }
    }

    #[test]
    fn memory_recall_config_validation_matches_shared_truth_source() {
        let json = fixture_json("memory_recall_config_contracts.json");

        for case in json["validation_cases"]
            .as_array()
            .expect("validation_cases should be an array")
        {
            let input = recall_config_input(&case["input"]);
            let error =
                normalize_memory_recall_config(input.as_ref()).expect_err("validation should fail");
            assert!(
                error.to_string().contains(
                    case["expected_error"]
                        .as_str()
                        .expect("expected_error should be string")
                )
            );
        }
    }

    #[test]
    fn zero_top_k_is_rejected() {
        let request = RetrieveRequest {
            top_k: 0,
            max_distance: 1.0,
            source_type: None,
            has_user_profile_filter: false,
        };
        let error = build_retrieve_query_spec(&request).expect_err("top_k=0 should fail");
        assert!(
            error
                .to_string()
                .contains("top_k must be greater than zero")
        );
    }
}
