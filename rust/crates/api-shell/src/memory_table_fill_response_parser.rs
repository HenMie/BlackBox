use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::collections::{BTreeMap, BTreeSet};
use uuid::Uuid;

use crate::memory_table_fill_apply_plan::MemoryTableFillInstructionPlan;
use crate::memory_table_fill_apply_runtime::MemoryTableFillApplyRuntimeRequest;

pub const MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE: &str = "Memory table-fill response parser is Phase D prep only: it parses legacy JSON and CoAT tableEdit LLM output into Rust-side apply instructions and can assemble a repository-neutral apply request, but it does not call LLMs, write token usage, enqueue Redis/TaskIQ work, register a public /api/v1/memory route, invoke production memory_rebuild table_fill/all, replace Python generate_fill_instructions/apply_fill_instructions/auto_fill_if_due, migrate table_fill/all runtime ownership, or retire Python.";

const BUILTIN_TABLES: [&str; 6] = [
    "world_anchor",
    "mental_state",
    "characters",
    "tasks",
    "chat_summaries",
    "events",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillColumnDescriptor {
    pub key: String,
    #[serde(default)]
    pub typed_field: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, Default)]
pub struct MemoryTableFillResponseParserContext {
    #[serde(default)]
    pub valid_tables: Vec<String>,
    #[serde(default)]
    pub builtin_tables: Vec<String>,
    #[serde(default)]
    pub table_index_map: BTreeMap<usize, String>,
    #[serde(default)]
    pub row_id_map: BTreeMap<String, Vec<Uuid>>,
    #[serde(default)]
    pub column_maps: BTreeMap<String, Vec<MemoryTableFillColumnDescriptor>>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryTableFillResponseParserSkip {
    pub op: Option<String>,
    pub table: Option<String>,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillParsedResponse {
    pub thought: Option<String>,
    pub instructions: Vec<MemoryTableFillInstructionPlan>,
    pub response_format: String,
    pub skipped: Vec<MemoryTableFillResponseParserSkip>,
    pub stop_line: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillParseRequest {
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub content: String,
    #[serde(default)]
    pub context: MemoryTableFillResponseParserContext,
    #[serde(default)]
    pub source_message_ids: Vec<Uuid>,
    #[serde(default)]
    pub chat_summary_metadata: Map<String, Value>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MemoryTableFillParseResponse {
    pub parsed: MemoryTableFillParsedResponse,
    pub apply_request: MemoryTableFillApplyRuntimeRequest,
    pub runtime_owner: String,
    pub stop_line: String,
}

pub fn parse_memory_table_fill_apply_request(
    request: &MemoryTableFillParseRequest,
) -> MemoryTableFillParseResponse {
    let parsed = parse_memory_table_fill_llm_response(&request.content, &request.context);
    let apply_request = build_memory_table_fill_apply_runtime_request_from_response(
        request.user_id,
        request.character_id,
        &parsed,
        request.source_message_ids.clone(),
        request.chat_summary_metadata.clone(),
    );
    MemoryTableFillParseResponse {
        parsed,
        apply_request,
        runtime_owner: "rust parser/assembler only; Python production owner remains".to_string(),
        stop_line: MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.to_string(),
    }
}

pub fn parse_memory_table_fill_llm_response(
    content: &str,
    context: &MemoryTableFillResponseParserContext,
) -> MemoryTableFillParsedResponse {
    if content.contains("<tableEdit>") && !context.table_index_map.is_empty() {
        return parse_memory_table_fill_coat_response(content, context);
    }
    parse_memory_table_fill_json_response(content, context)
}

pub fn parse_memory_table_fill_json_response(
    content: &str,
    context: &MemoryTableFillResponseParserContext,
) -> MemoryTableFillParsedResponse {
    let payload = extract_fenced_json_payload(content);
    let valid_tables = valid_table_set(context);
    let mut skipped = Vec::new();

    let parsed: Value = match serde_json::from_str(payload.trim()) {
        Ok(value) => value,
        Err(error) => {
            return MemoryTableFillParsedResponse {
                thought: None,
                instructions: vec![],
                response_format: "json".to_string(),
                skipped: vec![MemoryTableFillResponseParserSkip {
                    op: None,
                    table: None,
                    reason: format!("failed to parse JSON response: {error}"),
                }],
                stop_line: MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.to_string(),
            };
        }
    };

    let Some(object) = parsed.as_object() else {
        return MemoryTableFillParsedResponse {
            thought: None,
            instructions: vec![],
            response_format: "json".to_string(),
            skipped: vec![MemoryTableFillResponseParserSkip {
                op: None,
                table: None,
                reason: "JSON response must be an object".to_string(),
            }],
            stop_line: MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.to_string(),
        };
    };

    let thought = object
        .get("thought")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .map(ToOwned::to_owned);

    let mut instructions = Vec::new();
    if let Some(raw_instructions) = object.get("instructions").and_then(Value::as_array) {
        for item in raw_instructions {
            let Some(item_object) = item.as_object() else {
                skipped.push(MemoryTableFillResponseParserSkip {
                    op: None,
                    table: None,
                    reason: "instruction must be an object".to_string(),
                });
                continue;
            };
            let table = item_object
                .get("table")
                .and_then(Value::as_str)
                .unwrap_or_default()
                .to_string();
            let op = item_object
                .get("op")
                .and_then(Value::as_str)
                .unwrap_or_default()
                .to_string();
            if !valid_tables.contains(&table) {
                skipped.push(MemoryTableFillResponseParserSkip {
                    op: Some(op),
                    table: Some(table),
                    reason: "invalid table".to_string(),
                });
                continue;
            }

            let record_id = match item_object.get("record_id") {
                Some(Value::String(raw)) if !raw.trim().is_empty() => match Uuid::parse_str(raw) {
                    Ok(id) => Some(id),
                    Err(_) => {
                        skipped.push(MemoryTableFillResponseParserSkip {
                            op: Some(op),
                            table: Some(table),
                            reason: "invalid record_id".to_string(),
                        });
                        continue;
                    }
                },
                _ => None,
            };

            if matches!(op.as_str(), "update" | "delete") && record_id.is_none() {
                skipped.push(MemoryTableFillResponseParserSkip {
                    op: Some(op),
                    table: Some(table),
                    reason: "record_id required for update/delete".to_string(),
                });
                continue;
            }

            instructions.push(MemoryTableFillInstructionPlan {
                op,
                table,
                record_id,
                data: item_object
                    .get("data")
                    .and_then(Value::as_object)
                    .cloned()
                    .unwrap_or_default(),
            });
        }
    }

    MemoryTableFillParsedResponse {
        thought,
        instructions,
        response_format: "json".to_string(),
        skipped,
        stop_line: MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.to_string(),
    }
}

pub fn parse_memory_table_fill_coat_response(
    content: &str,
    context: &MemoryTableFillResponseParserContext,
) -> MemoryTableFillParsedResponse {
    let thought = extract_tag_content(content, "thought")
        .or_else(|| extract_tag_content(content, "think"))
        .map(|value| value.trim().to_string())
        .filter(|value| !value.is_empty());
    let edit_content = extract_tag_content(content, "tableEdit")
        .unwrap_or_default()
        .replace("<!--", "")
        .replace("-->", "");

    let parsed_calls = parse_coat_instruction_calls(&edit_content);
    let mut instructions = Vec::new();
    let mut skipped = Vec::new();

    for call in parsed_calls {
        match call {
            ParsedCoatCall::Insert {
                table_index,
                raw_data,
            } => {
                let Some(table) = context.table_index_map.get(&table_index).cloned() else {
                    skipped.push(MemoryTableFillResponseParserSkip {
                        op: Some("insert".to_string()),
                        table: None,
                        reason: format!("unknown table index {table_index}"),
                    });
                    continue;
                };
                instructions.push(MemoryTableFillInstructionPlan {
                    op: "insert".to_string(),
                    data: map_memory_table_fill_coat_data(&raw_data, &table, context),
                    table,
                    record_id: None,
                });
            }
            ParsedCoatCall::Update {
                table_index,
                row_index,
                raw_data,
            } => {
                let Some(table) = context.table_index_map.get(&table_index).cloned() else {
                    skipped.push(MemoryTableFillResponseParserSkip {
                        op: Some("update".to_string()),
                        table: None,
                        reason: format!("unknown table index {table_index}"),
                    });
                    continue;
                };
                let Some(record_id) = record_id_for_row(&table, row_index, context) else {
                    skipped.push(MemoryTableFillResponseParserSkip {
                        op: Some("update".to_string()),
                        table: Some(table),
                        reason: format!("row index {row_index} out of range"),
                    });
                    continue;
                };
                instructions.push(MemoryTableFillInstructionPlan {
                    op: "update".to_string(),
                    data: map_memory_table_fill_coat_data(&raw_data, &table, context),
                    table,
                    record_id: Some(record_id),
                });
            }
            ParsedCoatCall::Delete {
                table_index,
                row_index,
            } => {
                let Some(table) = context.table_index_map.get(&table_index).cloned() else {
                    skipped.push(MemoryTableFillResponseParserSkip {
                        op: Some("delete".to_string()),
                        table: None,
                        reason: format!("unknown table index {table_index}"),
                    });
                    continue;
                };
                let Some(record_id) = record_id_for_row(&table, row_index, context) else {
                    skipped.push(MemoryTableFillResponseParserSkip {
                        op: Some("delete".to_string()),
                        table: Some(table),
                        reason: format!("row index {row_index} out of range"),
                    });
                    continue;
                };
                instructions.push(MemoryTableFillInstructionPlan {
                    op: "delete".to_string(),
                    table,
                    record_id: Some(record_id),
                    data: Map::new(),
                });
            }
            ParsedCoatCall::Skipped { op, reason } => {
                skipped.push(MemoryTableFillResponseParserSkip {
                    op: Some(op),
                    table: None,
                    reason,
                })
            }
        }
    }

    MemoryTableFillParsedResponse {
        thought,
        instructions,
        response_format: "coat".to_string(),
        skipped,
        stop_line: MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.to_string(),
    }
}

pub fn map_memory_table_fill_coat_data(
    raw_data: &Map<String, Value>,
    table_name: &str,
    context: &MemoryTableFillResponseParserContext,
) -> Map<String, Value> {
    let columns = context
        .column_maps
        .get(table_name)
        .map(Vec::as_slice)
        .unwrap_or(&[]);
    let builtin = is_builtin_table(table_name, context);
    let mut typed = Map::new();
    let mut content = Map::new();

    for (idx_str, value) in raw_data {
        let Ok(idx) = idx_str.parse::<usize>() else {
            content.insert(idx_str.clone(), value.clone());
            continue;
        };
        if let Some(column) = columns.get(idx) {
            if builtin
                && let Some(typed_field) = column.typed_field.as_deref()
                && !typed_field.is_empty()
            {
                typed.insert(typed_field.to_string(), value.clone());
            } else {
                content.insert(column.key.clone(), value.clone());
            }
        } else {
            content.insert(format!("col_{idx_str}"), value.clone());
        }
    }

    typed.insert("content".to_string(), Value::Object(content));
    typed
}

pub fn build_memory_table_fill_apply_runtime_request_from_response(
    user_id: Uuid,
    character_id: Uuid,
    parsed: &MemoryTableFillParsedResponse,
    source_message_ids: Vec<Uuid>,
    chat_summary_metadata: Map<String, Value>,
) -> MemoryTableFillApplyRuntimeRequest {
    MemoryTableFillApplyRuntimeRequest {
        user_id,
        character_id,
        instructions: parsed.instructions.clone(),
        source_message_ids,
        chat_summary_metadata,
    }
}

pub fn parse_memory_table_fill_apply_runtime_request(
    user_id: Uuid,
    character_id: Uuid,
    content: &str,
    context: &MemoryTableFillResponseParserContext,
    source_message_ids: Vec<Uuid>,
    chat_summary_metadata: Map<String, Value>,
) -> (
    MemoryTableFillParsedResponse,
    MemoryTableFillApplyRuntimeRequest,
) {
    let parsed = parse_memory_table_fill_llm_response(content, context);
    let request = build_memory_table_fill_apply_runtime_request_from_response(
        user_id,
        character_id,
        &parsed,
        source_message_ids,
        chat_summary_metadata,
    );
    (parsed, request)
}

fn extract_fenced_json_payload(content: &str) -> &str {
    let Some(first_fence) = content.find("```") else {
        return content.trim();
    };
    let after_fence = &content[first_fence + 3..];
    let Some(second_fence) = after_fence.find("```") else {
        return content.trim();
    };
    let mut body = &after_fence[..second_fence];
    let trimmed_start = body.trim_start();
    if let Some(rest) = trimmed_start.strip_prefix("json")
        && rest.chars().next().is_none_or(char::is_whitespace)
    {
        body = rest;
    }
    body.trim()
}

fn extract_tag_content(content: &str, tag: &str) -> Option<String> {
    let open = format!("<{tag}>");
    let close = format!("</{tag}>");
    let start = content.find(&open)? + open.len();
    let end = content[start..].find(&close)? + start;
    Some(content[start..end].to_string())
}

#[derive(Debug, Clone, PartialEq)]
enum ParsedCoatCall {
    Insert {
        table_index: usize,
        raw_data: Map<String, Value>,
    },
    Update {
        table_index: usize,
        row_index: usize,
        raw_data: Map<String, Value>,
    },
    Delete {
        table_index: usize,
        row_index: usize,
    },
    Skipped {
        op: String,
        reason: String,
    },
}

fn parse_coat_instruction_calls(edit_content: &str) -> Vec<ParsedCoatCall> {
    let mut calls = Vec::new();
    let mut i = 0;
    while i < edit_content.len() {
        let next = [
            edit_content[i..]
                .find("insertRow(")
                .map(|pos| ("insert", i + pos, "insertRow(".len())),
            edit_content[i..]
                .find("updateRow(")
                .map(|pos| ("update", i + pos, "updateRow(".len())),
            edit_content[i..]
                .find("deleteRow(")
                .map(|pos| ("delete", i + pos, "deleteRow(".len())),
        ]
        .into_iter()
        .flatten()
        .min_by_key(|(_, pos, _)| *pos);

        let Some((op, pos, prefix_len)) = next else {
            break;
        };
        let args_start = pos + prefix_len;
        match op {
            "delete" => {
                let Some(close) = edit_content[args_start..]
                    .find(')')
                    .map(|pos| args_start + pos)
                else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "delete".to_string(),
                        reason: "missing closing parenthesis".to_string(),
                    });
                    i = args_start;
                    continue;
                };
                let parts: Vec<&str> = edit_content[args_start..close]
                    .split(',')
                    .map(str::trim)
                    .collect();
                if parts.len() == 2 {
                    match (
                        parse_non_negative_index(parts[0]),
                        parse_non_negative_index(parts[1]),
                    ) {
                        (Some(table_index), Some(row_index)) => {
                            calls.push(ParsedCoatCall::Delete {
                                table_index,
                                row_index,
                            })
                        }
                        _ => calls.push(ParsedCoatCall::Skipped {
                            op: "delete".to_string(),
                            reason: "invalid table or row index".to_string(),
                        }),
                    }
                }
                i = close + 1;
            }
            "insert" => {
                let Some(comma) = edit_content[args_start..]
                    .find(',')
                    .map(|pos| args_start + pos)
                else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "insert".to_string(),
                        reason: "missing table/data separator".to_string(),
                    });
                    i = args_start;
                    continue;
                };
                let Some(table_index) =
                    parse_non_negative_index(edit_content[args_start..comma].trim())
                else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "insert".to_string(),
                        reason: "invalid table index".to_string(),
                    });
                    i = comma + 1;
                    continue;
                };
                let Some(brace_pos) = edit_content[comma + 1..]
                    .find('{')
                    .map(|pos| comma + 1 + pos)
                else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "insert".to_string(),
                        reason: "missing JSON object".to_string(),
                    });
                    i = comma + 1;
                    continue;
                };
                match parse_json_object_at(edit_content, brace_pos) {
                    Some((raw_data, consumed)) => {
                        calls.push(ParsedCoatCall::Insert {
                            table_index,
                            raw_data,
                        });
                        i = brace_pos + consumed;
                    }
                    None => {
                        calls.push(ParsedCoatCall::Skipped {
                            op: "insert".to_string(),
                            reason: "invalid JSON object".to_string(),
                        });
                        i = brace_pos + 1;
                    }
                }
            }
            "update" => {
                let Some(first_comma) = edit_content[args_start..]
                    .find(',')
                    .map(|pos| args_start + pos)
                else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "update".to_string(),
                        reason: "missing row index".to_string(),
                    });
                    i = args_start;
                    continue;
                };
                let Some(second_comma) = edit_content[first_comma + 1..]
                    .find(',')
                    .map(|pos| first_comma + 1 + pos)
                else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "update".to_string(),
                        reason: "missing data separator".to_string(),
                    });
                    i = first_comma + 1;
                    continue;
                };
                let table_index =
                    parse_non_negative_index(edit_content[args_start..first_comma].trim());
                let row_index =
                    parse_non_negative_index(edit_content[first_comma + 1..second_comma].trim());
                let (Some(table_index), Some(row_index)) = (table_index, row_index) else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "update".to_string(),
                        reason: "invalid table or row index".to_string(),
                    });
                    i = second_comma + 1;
                    continue;
                };
                let Some(brace_pos) = edit_content[second_comma + 1..]
                    .find('{')
                    .map(|pos| second_comma + 1 + pos)
                else {
                    calls.push(ParsedCoatCall::Skipped {
                        op: "update".to_string(),
                        reason: "missing JSON object".to_string(),
                    });
                    i = second_comma + 1;
                    continue;
                };
                match parse_json_object_at(edit_content, brace_pos) {
                    Some((raw_data, consumed)) => {
                        calls.push(ParsedCoatCall::Update {
                            table_index,
                            row_index,
                            raw_data,
                        });
                        i = brace_pos + consumed;
                    }
                    None => {
                        calls.push(ParsedCoatCall::Skipped {
                            op: "update".to_string(),
                            reason: "invalid JSON object".to_string(),
                        });
                        i = brace_pos + 1;
                    }
                }
            }
            _ => unreachable!("known CoAT operation"),
        }
    }
    calls
}

fn parse_json_object_at(text: &str, start: usize) -> Option<(Map<String, Value>, usize)> {
    let slice = &text[start..];
    let consumed = json_object_byte_len(slice)?;
    let value: Value = serde_json::from_str(&slice[..consumed]).ok()?;
    value.as_object().cloned().map(|object| (object, consumed))
}

fn json_object_byte_len(slice: &str) -> Option<usize> {
    let mut depth = 0usize;
    let mut in_string = false;
    let mut escaped = false;

    for (index, ch) in slice.char_indices() {
        if in_string {
            if escaped {
                escaped = false;
                continue;
            }
            match ch {
                '\\' => escaped = true,
                '"' => in_string = false,
                _ => {}
            }
            continue;
        }

        match ch {
            '"' => in_string = true,
            '{' => depth += 1,
            '}' => {
                depth = depth.checked_sub(1)?;
                if depth == 0 {
                    return Some(index + ch.len_utf8());
                }
            }
            _ => {}
        }
    }

    None
}

fn parse_non_negative_index(raw: &str) -> Option<usize> {
    let value = raw.trim().parse::<isize>().ok()?;
    usize::try_from(value).ok()
}

fn valid_table_set(context: &MemoryTableFillResponseParserContext) -> BTreeSet<String> {
    if context.valid_tables.is_empty() {
        return BUILTIN_TABLES
            .iter()
            .map(|name| (*name).to_string())
            .collect();
    }
    context.valid_tables.iter().cloned().collect()
}

fn builtin_table_set(context: &MemoryTableFillResponseParserContext) -> BTreeSet<String> {
    if context.builtin_tables.is_empty() {
        return BUILTIN_TABLES
            .iter()
            .map(|name| (*name).to_string())
            .collect();
    }
    context.builtin_tables.iter().cloned().collect()
}

fn is_builtin_table(table_name: &str, context: &MemoryTableFillResponseParserContext) -> bool {
    builtin_table_set(context).contains(table_name)
}

fn record_id_for_row(
    table: &str,
    row_index: usize,
    context: &MemoryTableFillResponseParserContext,
) -> Option<Uuid> {
    context
        .row_id_map
        .get(table)
        .and_then(|rows| rows.get(row_index))
        .copied()
}

#[cfg(test)]
mod tests {
    use super::{
        MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE, MemoryTableFillColumnDescriptor,
        MemoryTableFillParseRequest, MemoryTableFillResponseParserContext,
        map_memory_table_fill_coat_data, parse_memory_table_fill_apply_request,
        parse_memory_table_fill_apply_runtime_request, parse_memory_table_fill_llm_response,
    };
    use serde_json::{Map, Value, json};
    use std::collections::BTreeMap;
    use uuid::Uuid;

    fn object(value: Value) -> Map<String, Value> {
        value.as_object().expect("fixture should be object").clone()
    }

    fn uuid(n: u128) -> Uuid {
        Uuid::from_u128(n)
    }

    fn context() -> MemoryTableFillResponseParserContext {
        let mut table_index_map = BTreeMap::new();
        table_index_map.insert(0, "tasks".to_string());
        table_index_map.insert(1, "custom_notes".to_string());

        let mut row_id_map = BTreeMap::new();
        row_id_map.insert("tasks".to_string(), vec![uuid(11), uuid(12)]);
        row_id_map.insert("custom_notes".to_string(), vec![uuid(21)]);

        let mut column_maps = BTreeMap::new();
        column_maps.insert(
            "tasks".to_string(),
            vec![
                MemoryTableFillColumnDescriptor {
                    key: "task_code".to_string(),
                    typed_field: Some("title".to_string()),
                },
                MemoryTableFillColumnDescriptor {
                    key: "status".to_string(),
                    typed_field: Some("status".to_string()),
                },
                MemoryTableFillColumnDescriptor {
                    key: "notes".to_string(),
                    typed_field: None,
                },
            ],
        );
        column_maps.insert(
            "custom_notes".to_string(),
            vec![MemoryTableFillColumnDescriptor {
                key: "note".to_string(),
                typed_field: Some("ignored_for_custom".to_string()),
            }],
        );

        MemoryTableFillResponseParserContext {
            valid_tables: vec!["tasks".to_string(), "events".to_string()],
            builtin_tables: vec![
                "world_anchor".to_string(),
                "mental_state".to_string(),
                "characters".to_string(),
                "tasks".to_string(),
                "chat_summaries".to_string(),
                "events".to_string(),
            ],
            table_index_map,
            row_id_map,
            column_maps,
        }
    }

    #[test]
    fn parses_fenced_legacy_json_and_assembles_apply_runtime_request() {
        let content = format!(
            "```json\n{}\n```",
            json!({
                "thought": "use recent messages",
                "instructions": [
                    {"op": "insert", "table": "tasks", "data": {"content": {"task_code": "Call Alice"}}},
                    {"op": "update", "table": "tasks", "record_id": uuid(42).to_string(), "data": {"content": {"status": "done"}}},
                    {"op": "delete", "table": "tasks"},
                    {"op": "insert", "table": "unknown", "data": {}}
                ]
            })
        );

        let (parsed, request) = parse_memory_table_fill_apply_runtime_request(
            uuid(1),
            uuid(2),
            &content,
            &context(),
            vec![uuid(3)],
            object(json!({"turn_start": 1, "turn_end": 2})),
        );

        assert_eq!(parsed.response_format, "json");
        assert_eq!(parsed.thought.as_deref(), Some("use recent messages"));
        assert_eq!(parsed.instructions.len(), 2);
        assert_eq!(parsed.skipped.len(), 2);
        assert_eq!(request.user_id, uuid(1));
        assert_eq!(request.character_id, uuid(2));
        assert_eq!(request.instructions, parsed.instructions);
        assert_eq!(request.source_message_ids, vec![uuid(3)]);
        assert_eq!(request.chat_summary_metadata["turn_end"], json!(2));
    }

    #[test]
    fn parse_request_response_keeps_apply_assembly_pure() {
        let request = MemoryTableFillParseRequest {
            user_id: uuid(1),
            character_id: uuid(2),
            content: json!({
                "instructions": [
                    {"op": "insert", "table": "tasks", "data": {"content": {"task_code": "Call Alice"}}}
                ]
            })
            .to_string(),
            context: context(),
            source_message_ids: vec![uuid(3)],
            chat_summary_metadata: object(json!({"turn_start": 1, "turn_end": 2})),
        };

        let response = parse_memory_table_fill_apply_request(&request);

        assert_eq!(
            response.runtime_owner,
            "rust parser/assembler only; Python production owner remains"
        );
        assert_eq!(response.parsed.instructions.len(), 1);
        assert_eq!(
            response.apply_request.instructions,
            response.parsed.instructions
        );
        assert_eq!(response.apply_request.source_message_ids, vec![uuid(3)]);
        assert_eq!(
            response.apply_request.chat_summary_metadata["turn_end"],
            json!(2)
        );
        assert_eq!(
            response.stop_line,
            MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE
        );
    }

    #[test]
    fn parses_coat_table_edit_maps_columns_and_row_indexes() {
        let content = r#"
<thought>patch structured memory</thought>
<tableEdit>
<!--
insertRow(0, {"0":"Call Alice","1":"pending","2":"from chat","9":"extra"})
updateRow(0, 1, {"1":"done"})
deleteRow(0, 0)
insertRow(1, {"0":"custom note"})
updateRow(0, 9, {"1":"ignored"})
-->
</tableEdit>
"#;

        let parsed = parse_memory_table_fill_llm_response(content, &context());

        assert_eq!(parsed.response_format, "coat");
        assert_eq!(parsed.thought.as_deref(), Some("patch structured memory"));
        assert_eq!(parsed.instructions.len(), 4);
        assert_eq!(parsed.instructions[0].op, "insert");
        assert_eq!(parsed.instructions[0].table, "tasks");
        assert_eq!(parsed.instructions[0].data["title"], json!("Call Alice"));
        assert_eq!(parsed.instructions[0].data["status"], json!("pending"));
        assert_eq!(
            parsed.instructions[0].data["content"]["notes"],
            json!("from chat")
        );
        assert_eq!(
            parsed.instructions[0].data["content"]["col_9"],
            json!("extra")
        );
        assert_eq!(parsed.instructions[1].record_id, Some(uuid(12)));
        assert_eq!(parsed.instructions[2].record_id, Some(uuid(11)));
        assert_eq!(parsed.instructions[3].table, "custom_notes");
        assert_eq!(
            parsed.instructions[3].data["content"]["note"],
            json!("custom note")
        );
        assert!(
            !parsed.instructions[3]
                .data
                .contains_key("ignored_for_custom")
        );
        assert_eq!(parsed.skipped.len(), 1);
        assert!(parsed.skipped[0].reason.contains("out of range"));
    }

    #[test]
    fn map_coat_data_keeps_non_numeric_keys_in_content() {
        let mapped = map_memory_table_fill_coat_data(
            &object(json!({"0": "Call Alice", "raw": "keep me"})),
            "tasks",
            &context(),
        );

        assert_eq!(mapped["title"], json!("Call Alice"));
        assert_eq!(mapped["content"]["raw"], json!("keep me"));
    }

    #[test]
    fn invalid_json_returns_empty_response_with_skip_reason() {
        let parsed = parse_memory_table_fill_llm_response("not json", &context());

        assert_eq!(parsed.response_format, "json");
        assert!(parsed.instructions.is_empty());
        assert_eq!(parsed.skipped.len(), 1);
        assert!(
            parsed.skipped[0]
                .reason
                .contains("failed to parse JSON response")
        );
    }

    #[test]
    fn stop_line_keeps_parser_nonclaims_explicit() {
        assert!(MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.contains("Phase D prep only"));
        assert!(
            MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.contains("legacy JSON and CoAT tableEdit")
        );
        assert!(MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.contains("does not call LLMs"));
        assert!(MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.contains("write token usage"));
        assert!(MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.contains("enqueue Redis/TaskIQ work"));
        assert!(
            MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.contains("public /api/v1/memory route")
        );
        assert!(
            MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE
                .contains("production memory_rebuild table_fill/all")
        );
        assert!(
            MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE
                .contains("migrate table_fill/all runtime ownership")
        );
        assert!(MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE.contains("retire Python"));
    }
}
