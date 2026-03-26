use std::collections::{BTreeSet, HashMap};

use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WritebackMessageInput {
    pub id: Uuid,
    pub role: String,
    pub content: Option<String>,
    pub created_at: Option<DateTime<Utc>>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WritebackChunkMetadata {
    pub speakers: Vec<String>,
    pub turn_count: usize,
    pub message_ids: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub date: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub time_start: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub time_end: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WritebackTextChunk {
    pub text: String,
    pub metadata: WritebackChunkMetadata,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WritebackVectorRecordPlan {
    pub content: String,
    pub chunk_metadata_json: String,
    pub source_message_ids: Vec<String>,
    pub user_profile_id: Option<Uuid>,
}

impl WritebackTextChunk {
    pub fn metadata_json(&self) -> Result<String, serde_json::Error> {
        serde_json::to_string(&self.metadata)
    }
}

pub fn chunk_messages_by_turns(
    messages: &[WritebackMessageInput],
    max_chunk_chars: usize,
    speaker_labels: Option<&HashMap<String, String>>,
) -> Vec<WritebackTextChunk> {
    if messages.is_empty() {
        return Vec::new();
    }

    let mut chunks: Vec<WritebackTextChunk> = Vec::new();
    let mut current_lines: Vec<String> = Vec::new();
    let mut current_len = 0usize;
    let mut speakers = BTreeSet::new();
    let mut first_ts: Option<DateTime<Utc>> = None;
    let mut last_ts: Option<DateTime<Utc>> = None;
    let mut current_message_ids: Vec<String> = Vec::new();

    let flush = |chunks: &mut Vec<WritebackTextChunk>,
                 current_lines: &mut Vec<String>,
                 current_len: &mut usize,
                 speakers: &mut BTreeSet<String>,
                 first_ts: &mut Option<DateTime<Utc>>,
                 last_ts: &mut Option<DateTime<Utc>>,
                 current_message_ids: &mut Vec<String>| {
        if current_lines.is_empty() {
            return;
        }
        let metadata = WritebackChunkMetadata {
            speakers: speakers.iter().cloned().collect(),
            turn_count: current_lines.len(),
            message_ids: current_message_ids.clone(),
            date: first_ts.map(|ts| ts.format("%Y-%m-%d").to_string()),
            time_start: first_ts.map(|ts| ts.format("%H:%M").to_string()),
            time_end: last_ts.map(|ts| ts.format("%H:%M").to_string()),
        };
        chunks.push(WritebackTextChunk {
            text: current_lines.join("\n"),
            metadata,
        });
        current_lines.clear();
        *current_len = 0;
        speakers.clear();
        *first_ts = None;
        *last_ts = None;
        current_message_ids.clear();
    };

    for message in messages {
        let content = message.content.as_deref().unwrap_or("").trim();
        if content.is_empty() {
            continue;
        }

        let speaker = speaker_labels
            .and_then(|labels| labels.get(&message.role))
            .cloned()
            .unwrap_or_else(|| message.role.clone());
        let line = format!("{speaker}: {content}");
        let line_len = line.chars().count();

        if !current_lines.is_empty() && current_len.saturating_add(line_len + 1) > max_chunk_chars {
            flush(
                &mut chunks,
                &mut current_lines,
                &mut current_len,
                &mut speakers,
                &mut first_ts,
                &mut last_ts,
                &mut current_message_ids,
            );
        }

        current_lines.push(line);
        current_len += line_len + 1;
        speakers.insert(speaker);
        current_message_ids.push(message.id.to_string());

        if let Some(created_at) = message.created_at {
            if first_ts.is_none() {
                first_ts = Some(created_at);
            }
            last_ts = Some(created_at);
        }

        if message.role == "assistant" && current_len >= max_chunk_chars / 2 {
            flush(
                &mut chunks,
                &mut current_lines,
                &mut current_len,
                &mut speakers,
                &mut first_ts,
                &mut last_ts,
                &mut current_message_ids,
            );
        }
    }

    flush(
        &mut chunks,
        &mut current_lines,
        &mut current_len,
        &mut speakers,
        &mut first_ts,
        &mut last_ts,
        &mut current_message_ids,
    );

    chunks
}

pub fn build_writeback_vector_record_plans(
    chunks: &[WritebackTextChunk],
    user_profile_id: Option<Uuid>,
) -> Result<Vec<WritebackVectorRecordPlan>, serde_json::Error> {
    chunks
        .iter()
        .map(|chunk| {
            let mut metadata = serde_json::to_value(&chunk.metadata)?;
            if let Some(profile_id) = user_profile_id
                && let serde_json::Value::Object(ref mut fields) = metadata
            {
                fields.insert(
                    "user_profile_id".to_string(),
                    serde_json::Value::String(profile_id.to_string()),
                );
            }
            Ok(WritebackVectorRecordPlan {
                content: chunk.text.clone(),
                chunk_metadata_json: serde_json::to_string(&metadata)?,
                source_message_ids: chunk.metadata.message_ids.clone(),
                user_profile_id,
            })
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;

    use chrono::{TimeZone, Utc};
    use uuid::Uuid;

    use super::{
        WritebackMessageInput, build_writeback_vector_record_plans, chunk_messages_by_turns,
    };

    fn msg(role: &str, content: &str, minute: u32) -> WritebackMessageInput {
        WritebackMessageInput {
            id: Uuid::new_v4(),
            role: role.to_string(),
            content: Some(content.to_string()),
            created_at: Some(Utc.with_ymd_and_hms(2026, 1, 15, 10, minute, 0).unwrap()),
        }
    }

    #[test]
    fn empty_messages_return_empty() {
        assert!(chunk_messages_by_turns(&[], 2000, None).is_empty());
    }

    #[test]
    fn basic_user_assistant_pair_creates_one_chunk() {
        let chunks = chunk_messages_by_turns(
            &[msg("user", "Hi there", 0), msg("assistant", "Hello!", 1)],
            5000,
            None,
        );
        assert_eq!(chunks.len(), 1);
        assert!(chunks[0].text.contains("user: Hi there"));
        assert!(chunks[0].text.contains("assistant: Hello!"));
    }

    #[test]
    fn custom_speaker_labels_replace_roles() {
        let mut labels = HashMap::new();
        labels.insert("user".to_string(), "小林".to_string());
        labels.insert("assistant".to_string(), "Ava".to_string());
        let chunks = chunk_messages_by_turns(
            &[msg("user", "Hi there", 0), msg("assistant", "Hello!", 1)],
            5000,
            Some(&labels),
        );
        assert!(chunks[0].text.contains("小林: Hi there"));
        assert!(chunks[0].text.contains("Ava: Hello!"));
        assert_eq!(
            chunks[0].metadata.speakers,
            vec!["Ava".to_string(), "小林".to_string()]
        );
    }

    #[test]
    fn oversized_transcript_splits_into_multiple_chunks() {
        let long = "X".repeat(600);
        let chunks = chunk_messages_by_turns(
            &[
                msg("user", &long, 0),
                msg("assistant", &long, 1),
                msg("user", "short", 2),
                msg("assistant", "also short", 3),
            ],
            800,
            None,
        );
        assert!(chunks.len() >= 2);
    }

    #[test]
    fn metadata_includes_turn_counts_dates_and_message_ids() {
        let user = msg("user", "Hello", 30);
        let assistant = msg("assistant", "Hi", 35);
        let chunks = chunk_messages_by_turns(&[user.clone(), assistant.clone()], 5000, None);
        assert_eq!(chunks[0].metadata.turn_count, 2);
        assert_eq!(chunks[0].metadata.date.as_deref(), Some("2026-01-15"));
        assert_eq!(chunks[0].metadata.time_start.as_deref(), Some("10:30"));
        assert_eq!(chunks[0].metadata.time_end.as_deref(), Some("10:35"));
        assert_eq!(
            chunks[0].metadata.message_ids,
            vec![user.id.to_string(), assistant.id.to_string()]
        );
    }

    #[test]
    fn empty_content_messages_are_skipped_and_not_tracked() {
        let empty = WritebackMessageInput {
            id: Uuid::new_v4(),
            role: "user".to_string(),
            content: Some("   ".to_string()),
            created_at: Some(Utc.with_ymd_and_hms(2026, 1, 15, 10, 0, 0).unwrap()),
        };
        let real = msg("assistant", "Real reply", 5);
        let chunks = chunk_messages_by_turns(&[empty.clone(), real.clone()], 5000, None);
        assert_eq!(chunks.len(), 1);
        assert_eq!(chunks[0].metadata.turn_count, 1);
        assert_eq!(chunks[0].metadata.message_ids, vec![real.id.to_string()]);
    }

    #[test]
    fn metadata_json_serializes_expected_fields() {
        let chunk = chunk_messages_by_turns(&[msg("user", "hello", 0)], 5000, None)
            .into_iter()
            .next()
            .expect("chunk should exist");
        let json = chunk.metadata_json().expect("json should serialize");
        assert!(json.contains("\"speakers\""));
        assert!(json.contains("\"turn_count\""));
        assert!(json.contains("\"message_ids\""));
    }

    #[test]
    fn vector_record_plan_injects_profile_id_into_metadata() {
        let chunk = chunk_messages_by_turns(
            &[msg("user", "hello", 0), msg("assistant", "world", 1)],
            5000,
            None,
        );
        let profile_id = Uuid::new_v4();
        let plans = build_writeback_vector_record_plans(&chunk, Some(profile_id))
            .expect("record plans should build");
        assert_eq!(plans.len(), 1);
        assert_eq!(plans[0].user_profile_id, Some(profile_id));
        assert_eq!(plans[0].source_message_ids.len(), 2);
        assert!(
            plans[0]
                .chunk_metadata_json
                .contains(&format!("\"user_profile_id\":\"{profile_id}\""))
        );
    }

    #[test]
    fn vector_record_plan_without_profile_id_preserves_chunk_metadata() {
        let chunk = chunk_messages_by_turns(&[msg("user", "hello", 0)], 5000, None);
        let plans =
            build_writeback_vector_record_plans(&chunk, None).expect("record plans should build");
        assert_eq!(plans.len(), 1);
        assert_eq!(plans[0].user_profile_id, None);
        assert!(plans[0].chunk_metadata_json.contains("\"message_ids\""));
        assert!(!plans[0].chunk_metadata_json.contains("user_profile_id"));
    }
}
