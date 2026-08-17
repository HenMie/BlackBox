use std::{
    collections::{BTreeMap, BTreeSet},
    convert::Infallible,
    sync::Arc,
    time::Duration,
};

use async_trait::async_trait;
use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
    response::{
        IntoResponse,
        sse::{Event, KeepAlive, Sse},
    },
};
use chrono::{DateTime, NaiveDateTime, Utc};
use futures_util::StreamExt;
use redis::AsyncCommands;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use thiserror::Error;
use tokio::time::{Instant, timeout};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;
use crate::candidate_write::{
    CandidateMemoryRebuildRuntimeCancelRequest, CandidateMemoryRebuildRuntimeCancelResponse,
    CandidateMemoryRebuildRuntimeStartRequest, CandidateMemoryRebuildRuntimeStartResponse,
    CandidateWriteError, CandidateWritePort, SqlxCandidateWriteRepository,
};
use crate::effective_active_message_queries::table_fill_conversation_messages_query;
use crate::memory_table_fill_apply_plan::MemoryTableFillInstructionPlan;
use crate::memory_table_fill_apply_runtime::{
    MemoryTableFillApplyRuntimeRequest, MemoryTableFillInstructionResult,
    apply_memory_table_fill_instructions,
};
use crate::memory_table_fill_auto_config_preflight::{
    MemoryTableFillAutoConfigPreflightError, validate_memory_table_fill_auto_config_ownership,
};
use crate::memory_table_fill_embedding_runtime::{
    MemoryTableFillEmbeddingCandidate, MemoryTableFillEmbeddingGateway,
    MemoryTableFillEmbeddingGatewayRequest, MemoryTableFillEmbeddingGatewayResponse,
    MemoryTableFillEmbeddingInstructionResult, MemoryTableFillEmbeddingRuntimeError,
    MemoryTableFillEmbeddingRuntimeRequest, apply_memory_table_fill_embedding_side_effects,
};
use crate::memory_table_fill_response_parser::{
    MemoryTableFillColumnDescriptor, MemoryTableFillResponseParserContext,
    parse_memory_table_fill_llm_response,
};
use crate::memory_table_fill_sql_repository::SqlxMemoryTableFillMutationRepository;
use crate::{
    MemoryRebuildActiveLookupRequest, MemoryRebuildControlPlaneResponseContract,
    MemoryRebuildEstimateContract, MemoryRebuildEstimateLookupRequest, MemoryRebuildLookupError,
    MemoryRebuildLookupPort, MemoryRebuildStatusLookupRequest,
    materialize_memory_rebuild_cancel_not_found_error,
    materialize_memory_rebuild_control_plane_response,
    materialize_memory_rebuild_start_conflict_error,
    materialize_memory_rebuild_start_enqueue_failure_error,
    materialize_memory_rebuild_status_not_found_error,
};
use blackbox_provider_gateway::{
    EmbeddingRuntimeResolver, ExecutedEmbeddingRuntime, ExecutedTextRuntime, Pricing,
    SqlxEmbeddingRuntimeResolver, SqlxTextRuntimeResolver, TextRuntimeResolver,
    execute_embedding_runtime, execute_text_runtime, resolve_embedding_runtime_request,
    resolve_text_runtime_request,
};
use blackbox_runtime_kernel::TokenUsageLedgerWrite;
use reqwest::Client;

const VECTOR_PREVIEW_CHARS: usize = 180;
const DEFAULT_TABLE_FILL_SCHEME_TEMPERATURE: f64 = 0.8;
const DEFAULT_TABLE_FILL_MAX_TOKENS: u32 = 4096;
const DEFAULT_TABLE_SCHEME_NAME: &str = "默认表格方案";
const DEFAULT_TABLE_SCHEME_DESCRIPTION: &str =
    "系统内置默认表格方案，包含6张记忆表的完整结构定义与填表规则。";
const DEFAULT_TABLE_SCHEME_JSON: &str =
    include_str!("../../../../../backend/app/services/table_scheme_default.json");
const DEFAULT_TABLE_FILL_SCHEME_JSON: &str =
    include_str!("../../../../../backend/app/services/table_fill_default_scheme.json");
const BUILTIN_TABLE_NAMES: [&str; 6] = [
    "world_anchor",
    "mental_state",
    "characters",
    "tasks",
    "chat_summaries",
    "events",
];
const ALLOWED_TABLE_FILL_BLOCK_ROLES: [&str; 3] = ["system", "user", "assistant"];
const MEMORY_HEALTH_AGGREGATE_TABLES: [&str; 3] =
    ["world_anchor", "mental_state", "chat_summaries"];
const MEMORY_HEALTH_STALE_SOURCE: &str = "message_delete_stale";
const MEMORY_HEALTH_REBUILD_CLEAR_SOURCE: &str = "rebuild_clear";
const WRITEBACK_PROGRESS_EVENT_NAME: &str = "writeback_progress";
const WRITEBACK_PROGRESS_STREAM_TIMEOUT: Duration = Duration::from_secs(120);
const WRITEBACK_PROGRESS_MESSAGE_TIMEOUT: Duration = Duration::from_secs(2);
const WRITEBACK_PROGRESS_KEEPALIVE: Duration = Duration::from_secs(10);

#[derive(Debug, Deserialize, Default)]
pub struct VectorListQuery {
    pub limit: Option<i64>,
    pub offset: Option<i64>,
}

#[derive(Debug, Deserialize, Default)]
pub struct VectorPageQuery {
    pub limit: Option<i64>,
    pub offset: Option<i64>,
    pub source_type: Option<String>,
    pub q: Option<String>,
    pub order: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct VectorDetailPath {
    pub character_id: Uuid,
    pub vector_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct TableSchemePath {
    pub scheme_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct TableFillSchemePath {
    pub scheme_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct TableFillSchemeBlockPath {
    pub block_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct AutoFillConfigPath {
    pub character_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MemorySupportCharacterPath {
    pub character_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MemoryRebuildCharacterPath {
    pub character_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MemoryRebuildStatusPath {
    pub character_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MemoryRebuildCancelPath {
    pub character_id: Uuid,
    pub job_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct WritebackStatusPath {
    pub message_id: String,
}

#[derive(Debug, Deserialize)]
pub struct WritebackProgressPath {
    pub message_id: String,
}

#[derive(Debug, Deserialize)]
pub struct DeprecatedWritebackStatusPath {
    pub character_id: Uuid,
    pub message_id: String,
}

#[derive(Debug, Deserialize)]
pub struct MemoryVisibilityConfigPath {
    pub character_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MemoryVisibilityConfigTablePath {
    pub character_id: Uuid,
    pub table_name: String,
}

#[derive(Debug, Deserialize)]
pub struct TableSchemeCreateRequest {
    pub name: String,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub tables: Option<Value>,
}

#[derive(Debug, Deserialize)]
pub struct TableSchemeUpdateRequest {
    #[serde(default)]
    pub name: Option<String>,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub tables: Option<Value>,
}

#[derive(Debug, Deserialize)]
pub struct TableFillSchemeBlockCreateRequest {
    #[serde(default = "default_table_fill_block_role")]
    pub role: String,
    pub title: String,
    #[serde(default)]
    pub content: String,
    #[serde(default = "default_true")]
    pub enabled: bool,
    #[serde(default)]
    pub order_no: i32,
}

#[derive(Debug, Deserialize)]
pub struct TableFillSchemeBlockUpdateRequest {
    #[serde(default)]
    pub role: Option<String>,
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub content: Option<String>,
    #[serde(default)]
    pub enabled: Option<bool>,
    #[serde(default)]
    pub order_no: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct TableFillSchemeCreateRequest {
    pub name: String,
    #[serde(default)]
    pub prompt_text: String,
    #[serde(default = "default_table_fill_scheme_temperature")]
    pub temperature: f64,
    #[serde(default)]
    pub blocks: Option<Vec<TableFillSchemeBlockCreateRequest>>,
}

#[derive(Debug, Deserialize)]
pub struct TableFillSchemeUpdateRequest {
    #[serde(default)]
    pub name: Option<String>,
    #[serde(default)]
    pub prompt_text: Option<String>,
    #[serde(default)]
    pub temperature: Option<f64>,
}

#[derive(Debug, Deserialize)]
pub struct TableFillGenerateRequest {
    pub character_id: Uuid,
    #[serde(default)]
    pub conversation_id: Option<Uuid>,
    #[serde(default)]
    pub table_names: Option<Vec<String>>,
    #[serde(default)]
    pub scheme_id: Option<Uuid>,
    #[serde(default)]
    pub table_scheme_id: Option<Uuid>,
    #[serde(default)]
    pub prompt_text: Option<String>,
    #[serde(default)]
    pub context_depth: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct MemoryRebuildStartRequest {
    pub mode: String,
    #[serde(default)]
    pub start_from: Option<u64>,
}

#[derive(Debug, Deserialize, Default)]
pub struct MemoryRebuildCancelQuery {
    #[serde(default)]
    pub discard: Option<bool>,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq)]
pub struct TableFillInstruction {
    pub op: String,
    pub table: String,
    #[serde(default)]
    pub record_id: Option<Uuid>,
    #[serde(default)]
    pub data: Option<Map<String, Value>>,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct TableFillResponse {
    pub thought: Option<String>,
    pub instructions: Vec<TableFillInstruction>,
    pub token_usage_recorded: bool,
    pub warnings: Vec<String>,
}

const TABLE_FILL_TOKEN_USAGE_LEDGER_WARNING: &str = "token_usage_ledger_write_failed";

#[derive(Debug, Deserialize)]
pub struct TableFillApplyRequest {
    pub character_id: Uuid,
    pub instructions: Vec<TableFillInstruction>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct InstructionResult {
    pub index: usize,
    pub success: bool,
    pub error: Option<String>,
    pub record_id: Option<Uuid>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct TableFillApplyResult {
    pub status: String,
    pub results: Vec<InstructionResult>,
    pub embedding_results: Vec<MemoryTableFillEmbeddingInstructionResult>,
}

#[derive(Debug, Deserialize)]
pub struct BlockReorderRequest {
    pub block_ids: Vec<Uuid>,
}

#[derive(Debug, Deserialize, Serialize, PartialEq, Eq)]
pub struct TableAutoFillConfig {
    #[serde(default = "default_true")]
    pub enabled: bool,
    #[serde(default)]
    pub context_depth: Option<i32>,
    #[serde(default)]
    pub update_frequency: Option<i32>,
}

#[derive(Debug, Deserialize)]
pub struct AutoFillConfigUpsertRequest {
    #[serde(default = "default_true")]
    pub enabled: bool,
    #[serde(default)]
    pub scheme_id: Option<Uuid>,
    #[serde(default)]
    pub table_scheme_id: Option<Uuid>,
    #[serde(default = "default_auto_fill_context_depth")]
    pub context_depth: i32,
    #[serde(default = "default_auto_fill_update_frequency")]
    pub update_frequency: i32,
    #[serde(default)]
    pub table_configs: BTreeMap<String, TableAutoFillConfig>,
}

#[derive(Debug, Deserialize, Default)]
pub struct MemoryRecordListQuery {
    pub limit: Option<i64>,
    pub offset: Option<i64>,
}

#[derive(Debug, Deserialize, Default)]
pub struct MemoryRecordSearchQuery {
    pub q: Option<String>,
}

#[derive(Debug, Deserialize, Default)]
pub struct MemoryAuditLogQuery {
    pub table_name: Option<String>,
    pub limit: Option<i64>,
    pub offset: Option<i64>,
}

#[derive(Debug, Deserialize)]
pub struct MemoryRecordCharacterPath {
    pub table_name: String,
    pub character_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MemoryRecordPath {
    pub table_name: String,
    pub id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct VisibilityConfigUpdateRequest {
    #[serde(default)]
    pub visible: Option<bool>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct WritebackStatusResponse {
    pub step: String,
    pub status: String,
    #[serde(default = "empty_json_object")]
    pub detail: Value,
}

enum WritebackProgressStreamState {
    Initial {
        snapshot: Option<WritebackStatusResponse>,
        live: Option<WritebackProgressLiveState>,
    },
    Live(WritebackProgressLiveState),
}

struct WritebackProgressLiveState {
    stream: redis::aio::PubSubStream,
    deadline: Instant,
}

#[derive(Debug, Clone, PartialEq)]
enum FieldPatch<T> {
    Absent,
    Present(Option<T>),
}

impl<T> Default for FieldPatch<T> {
    fn default() -> Self {
        Self::Absent
    }
}

#[derive(Debug, Default, Clone, PartialEq)]
struct MemoryRecordTypedPatch {
    name: FieldPatch<String>,
    relationship: FieldPatch<String>,
    description: FieldPatch<String>,
    recent_dynamics: FieldPatch<String>,
    title: FieldPatch<String>,
    status: FieldPatch<String>,
    summary: FieldPatch<String>,
    source_date: FieldPatch<DateTime<Utc>>,
    event_date: FieldPatch<DateTime<Utc>>,
    recent_life_track: FieldPatch<String>,
    conversation_id: FieldPatch<Uuid>,
    turn_start: FieldPatch<i32>,
    turn_end: FieldPatch<i32>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum MemoryRecordTableKind {
    WorldAnchor,
    MentalState,
    Characters,
    Tasks,
    ChatSummaries,
    Events,
    Generic,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct MemoryRecordTable {
    kind: MemoryRecordTableKind,
}

impl MemoryRecordTable {
    fn from_route_name(table_name: &str) -> Result<Self, ApiError> {
        validate_memory_record_table_name(table_name)?;
        let kind = match table_name {
            "world_anchor" => MemoryRecordTableKind::WorldAnchor,
            "mental_state" => MemoryRecordTableKind::MentalState,
            "characters" => MemoryRecordTableKind::Characters,
            "tasks" => MemoryRecordTableKind::Tasks,
            "chat_summaries" => MemoryRecordTableKind::ChatSummaries,
            "events" => MemoryRecordTableKind::Events,
            _ => MemoryRecordTableKind::Generic,
        };
        Ok(Self { kind })
    }

    fn sql_table(self) -> &'static str {
        match self.kind {
            MemoryRecordTableKind::WorldAnchor => "memory_world_anchor",
            MemoryRecordTableKind::MentalState => "memory_mental_state",
            MemoryRecordTableKind::Characters => "memory_characters",
            MemoryRecordTableKind::Tasks => "memory_tasks",
            MemoryRecordTableKind::ChatSummaries => "memory_chat_summaries",
            MemoryRecordTableKind::Events => "memory_events",
            MemoryRecordTableKind::Generic => "memory_generic",
        }
    }

    fn is_generic(self) -> bool {
        self.kind == MemoryRecordTableKind::Generic
    }

    fn is_single_row(self) -> bool {
        matches!(
            self.kind,
            MemoryRecordTableKind::WorldAnchor | MemoryRecordTableKind::MentalState
        )
    }

    fn is_vectorized(self) -> bool {
        matches!(
            self.kind,
            MemoryRecordTableKind::Characters
                | MemoryRecordTableKind::Tasks
                | MemoryRecordTableKind::Events
        )
    }

    fn search_fields(self) -> &'static [&'static str] {
        match self.kind {
            MemoryRecordTableKind::Characters => &["name", "description"],
            MemoryRecordTableKind::Tasks => &["title"],
            MemoryRecordTableKind::ChatSummaries => &["summary"],
            MemoryRecordTableKind::Events => &["title", "description"],
            _ => &[],
        }
    }

    fn allows_field(self, field: &str) -> bool {
        match self.kind {
            MemoryRecordTableKind::WorldAnchor => field == "recent_life_track",
            MemoryRecordTableKind::MentalState => false,
            MemoryRecordTableKind::Characters => {
                matches!(
                    field,
                    "name" | "relationship" | "description" | "recent_dynamics"
                )
            }
            MemoryRecordTableKind::Tasks => matches!(field, "title" | "status"),
            MemoryRecordTableKind::ChatSummaries => {
                matches!(
                    field,
                    "summary" | "source_date" | "conversation_id" | "turn_start" | "turn_end"
                )
            }
            MemoryRecordTableKind::Events => {
                matches!(field, "title" | "event_date" | "description")
            }
            MemoryRecordTableKind::Generic => false,
        }
    }
}

#[derive(Debug, Clone)]
struct VectorRow {
    id: Uuid,
    content: String,
    source_type: String,
    chunk_metadata: Option<String>,
    user_profile_id: Option<Uuid>,
    source_message_ids: Option<Value>,
    created_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct TableSchemeRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    user_id: Uuid,
    name: String,
    description: Option<String>,
    is_system: bool,
    tables: Value,
}

#[derive(Debug, Clone)]
struct TableFillSchemeRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    user_id: Uuid,
    name: String,
    prompt_text: String,
    temperature: f64,
    is_default: bool,
    blocks: Value,
}

#[derive(Debug, Clone)]
struct AutoFillConfigRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    user_id: Uuid,
    character_id: Uuid,
    enabled: bool,
    scheme_id: Option<Uuid>,
    table_scheme_id: Option<Uuid>,
    context_depth: i32,
    update_frequency: i32,
    table_configs: Value,
}

#[derive(Debug, Clone)]
struct MemoryAuditLogRow {
    id: Uuid,
    table_name: String,
    record_id: Uuid,
    source: String,
    change_patch: Option<Value>,
    created_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct MemoryVisibilityConfigRow {
    id: Uuid,
    table_name: String,
    visible: bool,
}

#[derive(Debug, Clone)]
struct MemoryHealthEventRow {
    table_name: String,
    source: String,
    change_patch: Option<Value>,
    created_at: DateTime<Utc>,
}

#[derive(Debug, Clone)]
struct MemoryHealthRebuildJobRow {
    id: Uuid,
    payload: Option<Value>,
    result: Option<Value>,
    updated_at: Option<DateTime<Utc>>,
}

#[derive(Debug, Clone)]
struct MemoryRecordRow {
    id: Uuid,
    user_id: Uuid,
    character_id: Uuid,
    content: Option<Value>,
    version: i32,
    created_at: DateTime<Utc>,
    updated_at: Option<DateTime<Utc>>,
    name: Option<String>,
    relationship: Option<String>,
    description: Option<String>,
    recent_dynamics: Option<String>,
    title: Option<String>,
    status: Option<String>,
    summary: Option<String>,
    source_date: Option<DateTime<Utc>>,
    event_date: Option<DateTime<Utc>>,
    recent_life_track: Option<String>,
    conversation_id: Option<Uuid>,
    turn_start: Option<i32>,
    turn_end: Option<i32>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct TableFillPromptMessage {
    role: String,
    content: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct TableFillConversationMessage {
    role: String,
    content: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
struct TableFillUserContext {
    username: String,
    persona: String,
    signature: String,
    birthday: String,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct VectorRecordResponse {
    pub id: Uuid,
    pub content: String,
    pub source_type: String,
    pub chunk_metadata: Option<String>,
    pub user_profile_id: Option<Uuid>,
    pub source_message_ids: Option<Vec<String>>,
    pub content_preview: String,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct VectorPaginatedResponse {
    pub items: Vec<VectorRecordResponse>,
    pub total: i64,
    pub limit: i64,
    pub offset: i64,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct TableSchemeResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub user_id: Uuid,
    pub name: String,
    pub description: Option<String>,
    pub is_system: bool,
    pub tables: Value,
}

#[derive(Debug, Deserialize, Serialize, PartialEq, Eq)]
pub struct TableFillSchemeBlockResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub scheme_id: Uuid,
    pub role: String,
    pub title: String,
    pub content: String,
    pub enabled: bool,
    pub order_no: i32,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct TableFillSchemeResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub user_id: Uuid,
    pub name: String,
    pub prompt_text: String,
    pub temperature: f64,
    pub is_default: bool,
    pub blocks: Vec<TableFillSchemeBlockResponse>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct AutoFillConfigResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub enabled: bool,
    pub scheme_id: Option<Uuid>,
    pub table_scheme_id: Option<Uuid>,
    pub context_depth: i32,
    pub update_frequency: i32,
    pub table_configs: BTreeMap<String, TableAutoFillConfig>,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct AuditLogResponse {
    pub id: Uuid,
    pub table_name: String,
    pub record_id: Uuid,
    pub source: String,
    pub change_patch: Option<Value>,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct VisibilityConfigResponse {
    pub id: Uuid,
    pub table_name: String,
    pub visible: bool,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MemoryHealthTableStatus {
    pub table_name: String,
    pub status: String,
    pub reason: Option<String>,
    pub updated_at: DateTime<Utc>,
    pub source: String,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct MemoryHealthResponse {
    pub character_id: Uuid,
    pub is_stale: bool,
    pub stale_tables: Vec<String>,
    pub tables: Vec<MemoryHealthTableStatus>,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct MemoryRecordResponse {
    pub id: Uuid,
    pub user_id: Uuid,
    pub character_id: Uuid,
    pub content: Option<Value>,
    pub version: i32,
    pub created_at: DateTime<Utc>,
    pub updated_at: Option<DateTime<Utc>>,
    pub name: Option<String>,
    pub relationship: Option<String>,
    pub description: Option<String>,
    pub recent_dynamics: Option<String>,
    pub title: Option<String>,
    pub status: Option<String>,
    pub summary: Option<String>,
    pub source_date: Option<DateTime<Utc>>,
    pub event_date: Option<DateTime<Utc>>,
    pub recent_life_track: Option<String>,
    pub conversation_id: Option<Uuid>,
    pub turn_start: Option<i32>,
    pub turn_end: Option<i32>,
}

#[derive(Debug, Serialize, PartialEq)]
pub struct MemoryPaginatedResponse {
    pub items: Vec<MemoryRecordResponse>,
    pub total: i64,
    pub limit: i64,
    pub offset: i64,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

fn memory_rebuild_lookup_service(
    state: &AppState,
) -> Result<Arc<dyn MemoryRebuildLookupPort>, ApiError> {
    state
        .memory_rebuild_lookup
        .clone()
        .ok_or_else(|| ApiError::internal("memory rebuild lookup service is not configured"))
}

fn candidate_write_service(state: &AppState) -> Result<Arc<dyn CandidateWritePort>, ApiError> {
    state
        .candidate_write
        .clone()
        .ok_or_else(|| ApiError::internal("candidate write service is not configured"))
}

fn map_memory_rebuild_lookup_error(err: MemoryRebuildLookupError) -> ApiError {
    match err {
        MemoryRebuildLookupError::CharacterNotFound => {
            ApiError::not_found("Ai Character not found")
        }
        MemoryRebuildLookupError::NotFound => {
            ApiError::not_found(materialize_memory_rebuild_status_not_found_error().detail)
        }
        MemoryRebuildLookupError::CancelNotFound => {
            ApiError::not_found(materialize_memory_rebuild_cancel_not_found_error().detail)
        }
        MemoryRebuildLookupError::Database(_) => {
            ApiError::internal("Failed to load memory rebuild job")
        }
    }
}

fn map_memory_rebuild_start_error(err: CandidateWriteError) -> ApiError {
    match err {
        CandidateWriteError::OwnershipGate(detail)
            if detail.contains("A rebuild job is already active") =>
        {
            ApiError::conflict(materialize_memory_rebuild_start_conflict_error().detail)
        }
        CandidateWriteError::OwnershipGate(detail) | CandidateWriteError::Conflict(detail) => {
            ApiError::conflict(detail)
        }
        CandidateWriteError::NotFound(_) => ApiError::not_found("Ai Character not found"),
        CandidateWriteError::InvalidInput(detail) => ApiError::unprocessable(detail),
        CandidateWriteError::MissingConfig(_)
        | CandidateWriteError::Database(_)
        | CandidateWriteError::Redis(_)
        | CandidateWriteError::Serialization(_)
        | CandidateWriteError::EmbeddingRuntime(_)
        | CandidateWriteError::TextRuntime(_)
        | CandidateWriteError::TableFillApplyRuntime(_)
        | CandidateWriteError::TableFillEmbeddingRuntime(_)
        | CandidateWriteError::ArchiveIo(_)
        | CandidateWriteError::ArchivePath(_) => {
            ApiError::internal(materialize_memory_rebuild_start_enqueue_failure_error().detail)
        }
    }
}

fn map_memory_rebuild_cancel_error(err: CandidateWriteError) -> ApiError {
    match err {
        CandidateWriteError::NotFound(detail)
            if detail.contains("Job not found or not cancellable") =>
        {
            ApiError::not_found(materialize_memory_rebuild_cancel_not_found_error().detail)
        }
        CandidateWriteError::NotFound(detail) => ApiError::not_found(detail),
        CandidateWriteError::OwnershipGate(detail) | CandidateWriteError::Conflict(detail) => {
            ApiError::conflict(detail)
        }
        CandidateWriteError::InvalidInput(detail) => ApiError::unprocessable(detail),
        CandidateWriteError::MissingConfig(detail) => {
            ApiError::internal(format!("candidate write configuration missing: {detail}"))
        }
        CandidateWriteError::Database(_)
        | CandidateWriteError::Redis(_)
        | CandidateWriteError::Serialization(_)
        | CandidateWriteError::EmbeddingRuntime(_)
        | CandidateWriteError::TextRuntime(_)
        | CandidateWriteError::TableFillApplyRuntime(_)
        | CandidateWriteError::TableFillEmbeddingRuntime(_)
        | CandidateWriteError::ArchiveIo(_)
        | CandidateWriteError::ArchivePath(_) => ApiError::internal("Failed to cancel rebuild job"),
    }
}

fn list_vectors_base_query() -> &'static str {
    "SELECT id, content, source_type, chunk_metadata, user_profile_id, source_message_ids, created_at \
     FROM chat_memory_vectors WHERE user_id = "
}

fn vector_page_base_query() -> &'static str {
    "SELECT id, content, source_type, chunk_metadata, user_profile_id, source_message_ids, created_at \
     FROM chat_memory_vectors WHERE user_id = "
}

fn vector_page_count_base_query() -> &'static str {
    "SELECT COUNT(*)::BIGINT FROM chat_memory_vectors WHERE user_id = "
}

fn vector_detail_base_query() -> &'static str {
    "SELECT id, content, source_type, chunk_metadata, user_profile_id, source_message_ids, created_at \
     FROM chat_memory_vectors WHERE user_id = "
}

fn vector_clear_delete_query() -> &'static str {
    "DELETE FROM chat_memory_vectors WHERE user_id = $1 AND character_id = $2"
}

fn vector_clear_structured_embedding_queries() -> [&'static str; 3] {
    [
        "UPDATE memory_characters SET embedding = NULL WHERE user_id = $1 AND character_id = $2 AND embedding IS NOT NULL",
        "UPDATE memory_events SET embedding = NULL WHERE user_id = $1 AND character_id = $2 AND embedding IS NOT NULL",
        "UPDATE memory_tasks SET embedding = NULL WHERE user_id = $1 AND character_id = $2 AND embedding IS NOT NULL",
    ]
}

fn vector_clear_embedding_lock_reset_query() -> &'static str {
    "UPDATE ai_characters SET embedding_model = NULL, embedding_dim = 4096, updated_at = NOW() WHERE id = $1 AND user_id = $2"
}

fn vector_clear_audit_insert_query() -> &'static str {
    "INSERT INTO memory_audit_log \
     (id, user_id, character_id, table_name, record_id, source, change_patch, source_message_ids) \
     VALUES ($1, $2, $3, 'chat_memory_vectors', $4, 'user_vector_clear', $5, NULL)"
}

fn table_schemes_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, description, is_system, tables \
     FROM table_schemes \
     WHERE user_id = $1 \
     ORDER BY is_system DESC, created_at"
}

fn system_table_schemes_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, description, is_system, tables \
     FROM table_schemes \
     WHERE user_id = $1 AND is_system = TRUE \
     ORDER BY created_at, id"
}

fn insert_default_table_scheme_query() -> &'static str {
    "INSERT INTO table_schemes (id, user_id, name, description, is_system, tables) \
     VALUES ($1, $2, $3, $4, TRUE, $5) \
     RETURNING id, created_at, updated_at, user_id, name, description, is_system, tables"
}

fn demote_table_scheme_query() -> &'static str {
    "UPDATE table_schemes SET is_system = FALSE, updated_at = NOW() WHERE id = $1"
}

fn table_scheme_by_id_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, name, description, is_system, tables \
     FROM table_schemes \
     WHERE id = $1 AND user_id = $2"
}

fn insert_table_scheme_query() -> &'static str {
    "INSERT INTO table_schemes (id, user_id, name, description, is_system, tables) \
     VALUES ($1, $2, $3, $4, FALSE, $5) \
     RETURNING id, created_at, updated_at, user_id, name, description, is_system, tables"
}

fn delete_table_scheme_query() -> &'static str {
    "DELETE FROM table_schemes WHERE id = $1 AND user_id = $2"
}

fn table_fill_scheme_by_id_query() -> &'static str {
    "SELECT \
         s.id, s.created_at, s.updated_at, s.user_id, s.name, s.prompt_text, s.temperature, s.is_default, \
         COALESCE( \
             jsonb_agg( \
                 jsonb_build_object( \
                     'id', b.id, \
                     'created_at', b.created_at, \
                     'updated_at', b.updated_at, \
                     'scheme_id', b.scheme_id, \
                     'role', b.role, \
                     'title', b.title, \
                     'content', b.content, \
                     'enabled', b.enabled, \
                     'order_no', b.order_no \
                 ) ORDER BY b.order_no \
             ) FILTER (WHERE b.id IS NOT NULL), \
             '[]'::jsonb \
         ) AS blocks \
     FROM table_fill_schemes s \
     LEFT JOIN table_fill_scheme_blocks b ON b.scheme_id = s.id \
     WHERE s.id = $1 AND s.user_id = $2 \
     GROUP BY s.id, s.created_at, s.updated_at, s.user_id, s.name, s.prompt_text, s.temperature, s.is_default"
}

fn table_fill_schemes_query() -> &'static str {
    "SELECT \
         s.id, s.created_at, s.updated_at, s.user_id, s.name, s.prompt_text, s.temperature, s.is_default, \
         COALESCE( \
             jsonb_agg( \
                 jsonb_build_object( \
                     'id', b.id, \
                     'created_at', b.created_at, \
                     'updated_at', b.updated_at, \
                     'scheme_id', b.scheme_id, \
                     'role', b.role, \
                     'title', b.title, \
                     'content', b.content, \
                     'enabled', b.enabled, \
                     'order_no', b.order_no \
                 ) ORDER BY b.order_no \
             ) FILTER (WHERE b.id IS NOT NULL), \
             '[]'::jsonb \
         ) AS blocks \
     FROM table_fill_schemes s \
     LEFT JOIN table_fill_scheme_blocks b ON b.scheme_id = s.id \
     WHERE s.user_id = $1 \
     GROUP BY s.id, s.created_at, s.updated_at, s.user_id, s.name, s.prompt_text, s.temperature, s.is_default \
     ORDER BY s.created_at"
}

fn insert_table_fill_scheme_query() -> &'static str {
    "INSERT INTO table_fill_schemes (id, user_id, name, prompt_text, temperature, is_default) \
     VALUES ($1, $2, $3, $4, $5, FALSE)"
}

fn insert_table_fill_scheme_block_query() -> &'static str {
    "INSERT INTO table_fill_scheme_blocks (id, scheme_id, role, title, content, enabled, order_no) \
     VALUES ($1, $2, $3, $4, $5, $6, $7)"
}

fn table_fill_scheme_ownership_query() -> &'static str {
    "SELECT is_default FROM table_fill_schemes WHERE id = $1 AND user_id = $2"
}

fn table_fill_scheme_block_ownership_query() -> &'static str {
    "SELECT b.id, b.scheme_id, s.is_default \
     FROM table_fill_scheme_blocks b \
     JOIN table_fill_schemes s ON s.id = b.scheme_id \
     WHERE b.id = $1 AND s.user_id = $2"
}

fn table_fill_scheme_block_by_id_query() -> &'static str {
    "SELECT b.id, b.created_at, b.updated_at, b.scheme_id, b.role, b.title, b.content, b.enabled, b.order_no \
     FROM table_fill_scheme_blocks b \
     JOIN table_fill_schemes s ON s.id = b.scheme_id \
     WHERE b.id = $1 AND s.user_id = $2"
}

fn table_fill_scheme_delete_query() -> &'static str {
    "DELETE FROM table_fill_schemes WHERE id = $1 AND user_id = $2"
}

fn table_fill_scheme_block_delete_query() -> &'static str {
    "DELETE FROM table_fill_scheme_blocks WHERE id = $1"
}

fn auto_fill_config_query() -> &'static str {
    "SELECT id, created_at, updated_at, user_id, character_id, enabled, \
            scheme_id, table_scheme_id, context_depth, update_frequency, table_configs \
     FROM auto_fill_configs \
     WHERE user_id = $1 AND character_id = $2"
}

fn auto_fill_config_upsert_query() -> &'static str {
    "INSERT INTO auto_fill_configs \
        (id, user_id, character_id, enabled, scheme_id, table_scheme_id, context_depth, update_frequency, table_configs) \
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) \
     ON CONFLICT ON CONSTRAINT uq_autofill_user_character DO UPDATE SET \
        enabled = EXCLUDED.enabled, \
        scheme_id = EXCLUDED.scheme_id, \
        table_scheme_id = EXCLUDED.table_scheme_id, \
        context_depth = EXCLUDED.context_depth, \
        update_frequency = EXCLUDED.update_frequency, \
        table_configs = EXCLUDED.table_configs, \
        updated_at = NOW()"
}

fn memory_audit_log_list_base_query() -> &'static str {
    "SELECT id, table_name, record_id, source, change_patch, created_at \
     FROM memory_audit_log \
     WHERE user_id = "
}

fn push_memory_audit_log_pagination(
    builder: &mut QueryBuilder<'_, Postgres>,
    limit: i64,
    offset: i64,
) {
    builder
        .push(" ORDER BY created_at DESC, id DESC LIMIT ")
        .push_bind(limit)
        .push(" OFFSET ")
        .push_bind(offset);
}

fn memory_visibility_config_list_query() -> &'static str {
    "SELECT id, table_name, visible \
     FROM memory_visibility_config \
     WHERE user_id = $1 AND character_id = $2 \
     ORDER BY table_name"
}

fn memory_visibility_config_by_table_query() -> &'static str {
    "SELECT id, table_name, visible \
     FROM memory_visibility_config \
     WHERE user_id = $1 AND character_id = $2 AND table_name = $3"
}

fn memory_visibility_config_insert_query() -> &'static str {
    "INSERT INTO memory_visibility_config (id, user_id, character_id, table_name, visible) \
     VALUES ($1, $2, $3, $4, $5) \
     RETURNING id, table_name, visible"
}

fn memory_visibility_config_update_query() -> &'static str {
    "UPDATE memory_visibility_config \
     SET visible = $1, updated_at = NOW() \
     WHERE id = $2 \
     RETURNING id, table_name, visible"
}

fn memory_record_select_sql(table: MemoryRecordTable) -> String {
    let sql_table = table.sql_table();
    match table.kind {
        MemoryRecordTableKind::WorldAnchor => format!(
            "SELECT id, user_id, character_id, content, version, created_at, updated_at, \
             NULL::text AS name, NULL::text AS relationship, NULL::text AS description, \
             NULL::text AS recent_dynamics, NULL::text AS title, NULL::text AS status, \
             NULL::text AS summary, NULL::timestamptz AS source_date, NULL::timestamptz AS event_date, \
             recent_life_track, NULL::uuid AS conversation_id, NULL::integer AS turn_start, \
             NULL::integer AS turn_end FROM {sql_table}"
        ),
        MemoryRecordTableKind::MentalState => format!(
            "SELECT id, user_id, character_id, content, version, created_at, updated_at, \
             NULL::text AS name, NULL::text AS relationship, NULL::text AS description, \
             NULL::text AS recent_dynamics, NULL::text AS title, NULL::text AS status, \
             NULL::text AS summary, NULL::timestamptz AS source_date, NULL::timestamptz AS event_date, \
             NULL::text AS recent_life_track, NULL::uuid AS conversation_id, NULL::integer AS turn_start, \
             NULL::integer AS turn_end FROM {sql_table}"
        ),
        MemoryRecordTableKind::Characters => format!(
            "SELECT id, user_id, character_id, content, version, created_at, updated_at, \
             name, relationship, description, recent_dynamics, NULL::text AS title, NULL::text AS status, \
             NULL::text AS summary, NULL::timestamptz AS source_date, NULL::timestamptz AS event_date, \
             NULL::text AS recent_life_track, NULL::uuid AS conversation_id, NULL::integer AS turn_start, \
             NULL::integer AS turn_end FROM {sql_table}"
        ),
        MemoryRecordTableKind::Tasks => format!(
            "SELECT id, user_id, character_id, content, version, created_at, updated_at, \
             NULL::text AS name, NULL::text AS relationship, NULL::text AS description, \
             NULL::text AS recent_dynamics, title, status, NULL::text AS summary, \
             NULL::timestamptz AS source_date, NULL::timestamptz AS event_date, \
             NULL::text AS recent_life_track, NULL::uuid AS conversation_id, NULL::integer AS turn_start, \
             NULL::integer AS turn_end FROM {sql_table}"
        ),
        MemoryRecordTableKind::ChatSummaries => format!(
            "SELECT id, user_id, character_id, content, version, created_at, NULL::timestamptz AS updated_at, \
             NULL::text AS name, NULL::text AS relationship, NULL::text AS description, \
             NULL::text AS recent_dynamics, NULL::text AS title, NULL::text AS status, summary, source_date, \
             NULL::timestamptz AS event_date, NULL::text AS recent_life_track, conversation_id, turn_start, \
             turn_end FROM {sql_table}"
        ),
        MemoryRecordTableKind::Events => format!(
            "SELECT id, user_id, character_id, content, version, created_at, updated_at, \
             NULL::text AS name, NULL::text AS relationship, description, NULL::text AS recent_dynamics, \
             title, NULL::text AS status, NULL::text AS summary, NULL::timestamptz AS source_date, event_date, \
             NULL::text AS recent_life_track, NULL::uuid AS conversation_id, NULL::integer AS turn_start, \
             NULL::integer AS turn_end FROM {sql_table}"
        ),
        MemoryRecordTableKind::Generic => format!(
            "SELECT id, user_id, character_id, content, version, created_at, updated_at, \
             NULL::text AS name, NULL::text AS relationship, NULL::text AS description, \
             NULL::text AS recent_dynamics, NULL::text AS title, NULL::text AS status, \
             NULL::text AS summary, NULL::timestamptz AS source_date, NULL::timestamptz AS event_date, \
             NULL::text AS recent_life_track, NULL::uuid AS conversation_id, NULL::integer AS turn_start, \
             NULL::integer AS turn_end FROM {sql_table}"
        ),
    }
}

fn memory_record_insert_sql(table: MemoryRecordTable) -> &'static str {
    match table.kind {
        MemoryRecordTableKind::WorldAnchor => {
            "INSERT INTO memory_world_anchor \
             (id, user_id, character_id, content, recent_life_track, version) \
             VALUES ($1, $2, $3, $4, $5, 1)"
        }
        MemoryRecordTableKind::MentalState => {
            "INSERT INTO memory_mental_state (id, user_id, character_id, content, version) \
             VALUES ($1, $2, $3, $4, 1)"
        }
        MemoryRecordTableKind::Characters => {
            "INSERT INTO memory_characters \
             (id, user_id, character_id, content, name, relationship, description, recent_dynamics, version) \
             VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 1)"
        }
        MemoryRecordTableKind::Tasks => {
            "INSERT INTO memory_tasks \
             (id, user_id, character_id, content, title, status, version) \
             VALUES ($1, $2, $3, $4, $5, $6, 1)"
        }
        MemoryRecordTableKind::ChatSummaries => {
            "WITH conversation_scope AS ( \
               SELECT id FROM conversations \
               WHERE id = $7 AND user_id = $2 AND character_id = $3 \
               FOR UPDATE \
             ) \
             INSERT INTO memory_chat_summaries \
             (id, user_id, character_id, content, summary, source_date, conversation_id, turn_start, turn_end, version) \
             SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9, 1 \
             WHERE $7 IS NULL OR EXISTS (SELECT 1 FROM conversation_scope)"
        }
        MemoryRecordTableKind::Events => {
            "INSERT INTO memory_events \
             (id, user_id, character_id, content, title, event_date, description, version) \
             VALUES ($1, $2, $3, $4, $5, $6, $7, 1)"
        }
        MemoryRecordTableKind::Generic => {
            "INSERT INTO memory_generic \
             (id, user_id, character_id, table_name, content) \
             VALUES ($1, $2, $3, $4, $5)"
        }
    }
}

fn memory_audit_insert_query() -> &'static str {
    "INSERT INTO memory_audit_log \
     (id, user_id, character_id, table_name, record_id, source, change_patch, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, $6, $7, NULL)"
}

fn memory_health_latest_events_query() -> &'static str {
    "SELECT DISTINCT ON (table_name) table_name, source, change_patch, created_at \
     FROM memory_audit_log \
     WHERE user_id = $1 \
       AND character_id = $2 \
       AND table_name IN ('world_anchor', 'mental_state', 'chat_summaries') \
       AND source IN ('message_delete_stale', 'rebuild_clear') \
     ORDER BY table_name, created_at DESC, id DESC"
}

fn memory_health_completed_rebuild_job_query() -> &'static str {
    "SELECT id, payload, result, updated_at \
     FROM async_jobs \
     WHERE user_id = $1 \
       AND job_type = 'memory_rebuild' \
       AND status = 'completed' \
       AND payload->>'character_id' = $2 \
     ORDER BY updated_at DESC, created_at DESC \
     LIMIT 1"
}

fn memory_health_clear_audit_insert_query() -> &'static str {
    "INSERT INTO memory_audit_log \
     (id, user_id, character_id, table_name, record_id, source, change_patch, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, 'rebuild_clear', $6, NULL)"
}

fn vector_row_from_pg(row: sqlx::postgres::PgRow) -> VectorRow {
    VectorRow {
        id: row.get("id"),
        content: row.get("content"),
        source_type: row.get("source_type"),
        chunk_metadata: row.get("chunk_metadata"),
        user_profile_id: row.get("user_profile_id"),
        source_message_ids: row.get("source_message_ids"),
        created_at: row.get("created_at"),
    }
}

fn table_scheme_row_from_pg(row: sqlx::postgres::PgRow) -> TableSchemeRow {
    TableSchemeRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        user_id: row.get("user_id"),
        name: row.get("name"),
        description: row.get("description"),
        is_system: row.get("is_system"),
        tables: row.get("tables"),
    }
}

fn table_fill_scheme_row_from_pg(row: sqlx::postgres::PgRow) -> TableFillSchemeRow {
    TableFillSchemeRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        user_id: row.get("user_id"),
        name: row.get("name"),
        prompt_text: row.get("prompt_text"),
        temperature: row.get("temperature"),
        is_default: row.get("is_default"),
        blocks: row.get("blocks"),
    }
}

fn auto_fill_config_row_from_pg(row: sqlx::postgres::PgRow) -> AutoFillConfigRow {
    AutoFillConfigRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        enabled: row.get("enabled"),
        scheme_id: row.get("scheme_id"),
        table_scheme_id: row.get("table_scheme_id"),
        context_depth: row.get("context_depth"),
        update_frequency: row.get("update_frequency"),
        table_configs: row.get("table_configs"),
    }
}

fn memory_audit_log_row_from_pg(row: sqlx::postgres::PgRow) -> MemoryAuditLogRow {
    MemoryAuditLogRow {
        id: row.get("id"),
        table_name: row.get("table_name"),
        record_id: row.get("record_id"),
        source: row.get("source"),
        change_patch: row.get("change_patch"),
        created_at: row.get("created_at"),
    }
}

fn memory_visibility_config_row_from_pg(row: sqlx::postgres::PgRow) -> MemoryVisibilityConfigRow {
    MemoryVisibilityConfigRow {
        id: row.get("id"),
        table_name: row.get("table_name"),
        visible: row.get("visible"),
    }
}

fn memory_health_event_row_from_pg(row: sqlx::postgres::PgRow) -> MemoryHealthEventRow {
    MemoryHealthEventRow {
        table_name: row.get("table_name"),
        source: row.get("source"),
        change_patch: row.get("change_patch"),
        created_at: row.get("created_at"),
    }
}

fn memory_health_rebuild_job_row_from_pg(row: sqlx::postgres::PgRow) -> MemoryHealthRebuildJobRow {
    MemoryHealthRebuildJobRow {
        id: row.get("id"),
        payload: row.get("payload"),
        result: row.get("result"),
        updated_at: row.get("updated_at"),
    }
}

fn memory_record_row_from_pg(row: sqlx::postgres::PgRow) -> MemoryRecordRow {
    MemoryRecordRow {
        id: row.get("id"),
        user_id: row.get("user_id"),
        character_id: row.get("character_id"),
        content: row.get("content"),
        version: row.get("version"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        name: row.get("name"),
        relationship: row.get("relationship"),
        description: row.get("description"),
        recent_dynamics: row.get("recent_dynamics"),
        title: row.get("title"),
        status: row.get("status"),
        summary: row.get("summary"),
        source_date: row.get("source_date"),
        event_date: row.get("event_date"),
        recent_life_track: row.get("recent_life_track"),
        conversation_id: row.get("conversation_id"),
        turn_start: row.get("turn_start"),
        turn_end: row.get("turn_end"),
    }
}

fn table_fill_scheme_block_response_from_pg(
    row: sqlx::postgres::PgRow,
) -> TableFillSchemeBlockResponse {
    TableFillSchemeBlockResponse {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        scheme_id: row.get("scheme_id"),
        role: row.get("role"),
        title: row.get("title"),
        content: row.get("content"),
        enabled: row.get("enabled"),
        order_no: row.get("order_no"),
    }
}

fn build_vector_preview(content: &str) -> String {
    let normalized = content.replace('\n', " ").trim().to_string();
    if normalized.chars().count() <= VECTOR_PREVIEW_CHARS {
        return normalized;
    }

    let truncated = normalized
        .chars()
        .take(VECTOR_PREVIEW_CHARS)
        .collect::<String>();
    format!("{}…", truncated.trim_end())
}

fn normalize_source_message_ids(raw_ids: Option<Value>) -> Option<Vec<String>> {
    match raw_ids {
        Some(Value::Array(values)) => Some(
            values
                .into_iter()
                .map(|value| match value {
                    Value::String(inner) => inner,
                    other => other.to_string(),
                })
                .collect(),
        ),
        _ => None,
    }
}

fn response_from_vector_row(row: VectorRow) -> VectorRecordResponse {
    VectorRecordResponse {
        id: row.id,
        content_preview: build_vector_preview(&row.content),
        content: row.content,
        source_type: row.source_type,
        chunk_metadata: row.chunk_metadata,
        user_profile_id: row.user_profile_id,
        source_message_ids: normalize_source_message_ids(row.source_message_ids),
        created_at: row.created_at,
    }
}

fn response_from_table_scheme_row(row: TableSchemeRow) -> TableSchemeResponse {
    TableSchemeResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        user_id: row.user_id,
        name: row.name,
        description: row.description,
        is_system: row.is_system,
        tables: row.tables,
    }
}

fn response_from_table_fill_scheme_row(
    row: TableFillSchemeRow,
) -> Result<TableFillSchemeResponse, ApiError> {
    let blocks = serde_json::from_value(row.blocks)
        .map_err(|_| ApiError::internal("Failed to parse table fill scheme blocks"))?;

    Ok(TableFillSchemeResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        user_id: row.user_id,
        name: row.name,
        prompt_text: row.prompt_text,
        temperature: row.temperature,
        is_default: row.is_default,
        blocks,
    })
}

fn response_from_auto_fill_config_row(
    row: AutoFillConfigRow,
) -> Result<AutoFillConfigResponse, ApiError> {
    Ok(AutoFillConfigResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        user_id: row.user_id,
        character_id: row.character_id,
        enabled: row.enabled,
        scheme_id: row.scheme_id,
        table_scheme_id: row.table_scheme_id,
        context_depth: row.context_depth,
        update_frequency: row.update_frequency,
        table_configs: table_configs_from_json(row.table_configs)?,
    })
}

fn response_from_memory_audit_log_row(row: MemoryAuditLogRow) -> AuditLogResponse {
    AuditLogResponse {
        id: row.id,
        table_name: row.table_name,
        record_id: row.record_id,
        source: row.source,
        change_patch: row.change_patch,
        created_at: row.created_at,
    }
}

fn response_from_memory_visibility_config_row(
    row: MemoryVisibilityConfigRow,
) -> VisibilityConfigResponse {
    VisibilityConfigResponse {
        id: row.id,
        table_name: row.table_name,
        visible: row.visible,
    }
}

fn reason_from_memory_health_patch(change_patch: Option<&Value>) -> Option<String> {
    change_patch
        .and_then(Value::as_object)
        .and_then(|patch| patch.get("reason"))
        .and_then(Value::as_str)
        .map(ToOwned::to_owned)
}

fn response_from_memory_health_events(
    character_id: Uuid,
    latest_events: &BTreeMap<String, MemoryHealthEventRow>,
) -> MemoryHealthResponse {
    let mut stale_tables = Vec::new();
    let mut tables = Vec::new();

    for table_name in MEMORY_HEALTH_AGGREGATE_TABLES {
        let Some(event) = latest_events.get(table_name) else {
            continue;
        };
        let status = if event.source == MEMORY_HEALTH_STALE_SOURCE {
            stale_tables.push(table_name.to_string());
            "stale"
        } else if event.source == MEMORY_HEALTH_REBUILD_CLEAR_SOURCE {
            "healthy"
        } else {
            "healthy"
        };
        tables.push(MemoryHealthTableStatus {
            table_name: table_name.to_string(),
            status: status.to_string(),
            reason: reason_from_memory_health_patch(event.change_patch.as_ref()),
            updated_at: event.created_at,
            source: event.source.clone(),
        });
    }

    MemoryHealthResponse {
        character_id,
        is_stale: !stale_tables.is_empty(),
        stale_tables,
        tables,
    }
}

fn response_from_memory_record_row(row: MemoryRecordRow) -> MemoryRecordResponse {
    MemoryRecordResponse {
        id: row.id,
        user_id: row.user_id,
        character_id: row.character_id,
        content: row.content,
        version: row.version,
        created_at: row.created_at,
        updated_at: row.updated_at,
        name: row.name,
        relationship: row.relationship,
        description: row.description,
        recent_dynamics: row.recent_dynamics,
        title: row.title,
        status: row.status,
        summary: row.summary,
        source_date: row.source_date,
        event_date: row.event_date,
        recent_life_track: row.recent_life_track,
        conversation_id: row.conversation_id,
        turn_start: row.turn_start,
        turn_end: row.turn_end,
    }
}

fn default_table_fill_scheme_temperature() -> f64 {
    DEFAULT_TABLE_FILL_SCHEME_TEMPERATURE
}

fn default_table_fill_block_role() -> String {
    "system".to_string()
}

fn default_auto_fill_context_depth() -> i32 {
    3
}

fn default_auto_fill_update_frequency() -> i32 {
    1
}

fn default_true() -> bool {
    true
}

fn empty_json_object() -> Value {
    Value::Object(Map::new())
}

fn default_table_scheme_tables() -> Result<Value, ApiError> {
    serde_json::from_str(DEFAULT_TABLE_SCHEME_JSON)
        .map_err(|_| ApiError::internal("Failed to load default table scheme"))
}

fn default_table_fill_prompt_template() -> Result<String, ApiError> {
    let payload: Value = serde_json::from_str(DEFAULT_TABLE_FILL_SCHEME_JSON)
        .map_err(|_| ApiError::internal("Failed to load default table-fill scheme"))?;
    payload
        .get("prompt_template")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .map(ToOwned::to_owned)
        .ok_or_else(|| ApiError::internal("Failed to load default table-fill prompt"))
}

fn validate_table_fill_context_depth(value: Option<i32>) -> Result<i32, ApiError> {
    let depth = value.unwrap_or(3);
    if (1..=200).contains(&depth) {
        Ok(depth)
    } else {
        Err(ApiError::unprocessable(
            "context_depth must be between 1 and 200",
        ))
    }
}

fn builtin_table_name_set() -> BTreeSet<String> {
    BUILTIN_TABLE_NAMES
        .iter()
        .map(|table| (*table).to_string())
        .collect()
}

fn table_scheme_object(tables: Option<&Value>) -> Option<&Map<String, Value>> {
    tables.and_then(Value::as_object)
}

fn valid_table_names_for_scheme(table_scheme_tables: Option<&Value>) -> BTreeSet<String> {
    let mut names = builtin_table_name_set();
    if let Some(tables) = table_scheme_object(table_scheme_tables) {
        names.extend(tables.keys().cloned());
    }
    names
}

fn target_table_names(
    requested: Option<Vec<String>>,
    table_scheme_tables: Option<&Value>,
) -> Vec<String> {
    if let Some(requested) = requested {
        return requested;
    }
    if let Some(tables) = table_scheme_object(table_scheme_tables) {
        return tables.keys().cloned().collect();
    }
    BUILTIN_TABLE_NAMES
        .iter()
        .map(|table| (*table).to_string())
        .collect()
}

fn validate_table_fill_target_tables(
    target_tables: &[String],
    valid_names: &BTreeSet<String>,
) -> Result<(), ApiError> {
    for table_name in target_tables {
        validate_memory_record_table_name(table_name)?;
        if !valid_names.contains(table_name) {
            return Err(ApiError::bad_request(format!(
                "Invalid table name: {table_name}"
            )));
        }
    }
    Ok(())
}

fn typed_field_from_record(row: &MemoryRecordRow, field: &str) -> Option<Value> {
    match field {
        "name" => row.name.clone().map(Value::String),
        "relationship" => row.relationship.clone().map(Value::String),
        "description" => row.description.clone().map(Value::String),
        "recent_dynamics" => row.recent_dynamics.clone().map(Value::String),
        "title" => row.title.clone().map(Value::String),
        "status" => row.status.clone().map(Value::String),
        "summary" => row.summary.clone().map(Value::String),
        "source_date" => row
            .source_date
            .map(|value| Value::String(value.to_rfc3339())),
        "event_date" => row
            .event_date
            .map(|value| Value::String(value.to_rfc3339())),
        "recent_life_track" => row.recent_life_track.clone().map(Value::String),
        "conversation_id" => row
            .conversation_id
            .map(|value| Value::String(value.to_string())),
        "turn_start" => row.turn_start.map(|value| json!(value)),
        "turn_end" => row.turn_end.map(|value| json!(value)),
        _ => None,
    }
}

fn table_columns(table_scheme_tables: Option<&Value>, table_name: &str) -> Vec<Value> {
    table_scheme_object(table_scheme_tables)
        .and_then(|tables| tables.get(table_name))
        .and_then(|table| table.get("columns"))
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default()
}

fn serialize_memory_record_for_table_fill(row: &MemoryRecordRow, columns: &[Value]) -> Value {
    let mut payload = Map::new();
    payload.insert("id".to_string(), Value::String(row.id.to_string()));
    payload.insert("version".to_string(), json!(row.version));
    payload.insert(
        "content".to_string(),
        row.content.clone().unwrap_or_else(|| json!({})),
    );

    if columns.is_empty() {
        for field in [
            "name",
            "relationship",
            "description",
            "recent_dynamics",
            "title",
            "status",
            "summary",
            "source_date",
            "event_date",
            "recent_life_track",
        ] {
            if let Some(value) = typed_field_from_record(row, field) {
                payload.insert(field.to_string(), value);
            }
        }
    } else {
        for column in columns {
            let Some(typed_field) = column.get("typed_field").and_then(Value::as_str) else {
                continue;
            };
            if let Some(value) = typed_field_from_record(row, typed_field) {
                payload.insert(typed_field.to_string(), value);
            }
        }
    }

    Value::Object(payload)
}

fn table_fill_legacy_schema(table_name: &str) -> Option<Value> {
    match table_name {
        "world_anchor" => Some(json!({
            "type": "single-row",
            "typed_fields": {"recent_life_track": "string - 近期生活轨迹摘要"},
            "content": "JSONB 自由字段 - 存放世界/环境状态的结构化数据",
        })),
        "mental_state" => Some(json!({
            "type": "single-row",
            "typed_fields": {},
            "content": "JSONB 自由字段 - 存放角色心理/情绪状态的结构化数据",
        })),
        "characters" => Some(json!({
            "type": "multi-row",
            "typed_fields": {
                "name": "string (required) - 人物名称",
                "relationship": "string - 与用户的关系",
                "description": "string - 人物描述",
                "recent_dynamics": "string - 近期动态"
            },
            "content": "JSONB 自由字段 - 额外信息",
        })),
        "tasks" => Some(json!({
            "type": "multi-row",
            "typed_fields": {
                "title": "string (required) - 任务标题",
                "status": "string - 任务状态 (pending/in_progress/done)"
            },
            "content": "JSONB 自由字段 - 任务详情",
        })),
        "chat_summaries" => Some(json!({
            "type": "multi-row",
            "typed_fields": {
                "summary": "string (required) - 对话摘要内容",
                "source_date": "datetime - 摘要对应的日期"
            },
            "content": "JSONB 自由字段 - 额外元数据",
        })),
        "events" => Some(json!({
            "type": "multi-row",
            "typed_fields": {
                "title": "string (required) - 事件标题",
                "event_date": "datetime - 事件日期",
                "description": "string - 事件描述"
            },
            "content": "JSONB 自由字段 - 额外信息",
        })),
        _ => None,
    }
}

fn build_legacy_table_desc(table_name: &str) -> Vec<String> {
    let Some(schema) = table_fill_legacy_schema(table_name) else {
        return Vec::new();
    };
    let mut lines = vec![format!(
        "\n### {} ({})",
        table_name,
        schema
            .get("type")
            .and_then(Value::as_str)
            .unwrap_or("multi-row")
    )];
    if let Some(fields) = schema.get("typed_fields").and_then(Value::as_object)
        && !fields.is_empty()
    {
        lines.push("typed 字段:".to_string());
        for (field, desc) in fields {
            lines.push(format!(
                "  - {}: {}",
                field,
                desc.as_str().unwrap_or_default()
            ));
        }
    }
    lines.push(format!(
        "content: {}",
        schema
            .get("content")
            .and_then(Value::as_str)
            .unwrap_or_default()
    ));
    lines
}

fn build_table_desc(target_tables: &[String], table_scheme_tables: Option<&Value>) -> String {
    let mut lines = Vec::new();
    let scheme = table_scheme_object(table_scheme_tables);
    for table_name in target_tables {
        let Some(table_def) = scheme.and_then(|tables| tables.get(table_name)) else {
            lines.extend(build_legacy_table_desc(table_name));
            continue;
        };
        let row_type = if table_def
            .get("single_row")
            .and_then(Value::as_bool)
            .unwrap_or(false)
        {
            "single-row"
        } else {
            "multi-row"
        };
        let display = table_def
            .get("display_name")
            .and_then(Value::as_str)
            .unwrap_or(table_name);
        lines.push(format!("\n### {table_name} - {display} ({row_type})"));
        if let Some(desc) = table_def
            .get("description")
            .and_then(Value::as_str)
            .filter(|value| !value.is_empty())
        {
            lines.push(format!("说明: {desc}"));
        }
        if let Some(columns) = table_def.get("columns").and_then(Value::as_array)
            && !columns.is_empty()
        {
            lines.push("列定义:".to_string());
            for (index, column) in columns.iter().enumerate() {
                let key = column
                    .get("key")
                    .and_then(Value::as_str)
                    .map(ToOwned::to_owned)
                    .unwrap_or_else(|| format!("col_{index}"));
                let name = column.get("name").and_then(Value::as_str).unwrap_or(&key);
                let desc = column
                    .get("description")
                    .and_then(Value::as_str)
                    .unwrap_or_default();
                lines.push(format!("  - [列{index}] {key} ({name}): {desc}"));
                if let Some(examples) = column.get("examples").and_then(Value::as_array)
                    && !examples.is_empty()
                {
                    let rendered = examples
                        .iter()
                        .map(|value| {
                            value
                                .as_str()
                                .map(ToOwned::to_owned)
                                .unwrap_or_else(|| value.to_string())
                        })
                        .collect::<Vec<_>>()
                        .join(", ");
                    lines.push(format!("    示例: {rendered}"));
                }
            }
        }
        if let Some(rules) = table_def.get("rules").and_then(Value::as_object)
            && !rules.is_empty()
        {
            lines.push("填表规则:".to_string());
            for rule_key in ["init", "insert", "update", "delete"] {
                if let Some(rule_text) = rules
                    .get(rule_key)
                    .and_then(Value::as_str)
                    .filter(|value| !value.is_empty())
                {
                    lines.push(format!("  - {rule_key}: {rule_text}"));
                }
            }
        }
        if let Some(checks) = table_def
            .get("checks")
            .and_then(Value::as_str)
            .filter(|value| !value.is_empty())
        {
            lines.push(format!("检查: {checks}"));
        }
    }
    lines.join("\n")
}

fn record_to_coat_row(record: &Value, columns: &[Value]) -> Map<String, Value> {
    let mut row = Map::new();
    let content = record.get("content").and_then(Value::as_object);
    for (index, column) in columns.iter().enumerate() {
        let key = column
            .get("key")
            .and_then(Value::as_str)
            .unwrap_or_default();
        let typed_field = column.get("typed_field").and_then(Value::as_str);
        let value = typed_field
            .and_then(|field| record.get(field))
            .cloned()
            .or_else(|| content.and_then(|content| content.get(key)).cloned())
            .unwrap_or_else(|| Value::String(String::new()));
        row.insert(index.to_string(), value);
    }
    row
}

fn build_coat_table_data(
    target_tables: &[String],
    memory_data: &BTreeMap<String, Vec<Value>>,
    table_scheme_tables: Option<&Value>,
) -> String {
    let Some(scheme) = table_scheme_object(table_scheme_tables) else {
        return String::new();
    };
    let mut parts = Vec::new();
    for (index, table_name) in target_tables.iter().enumerate() {
        let table_def = scheme.get(table_name).cloned().unwrap_or_else(|| json!({}));
        let display = table_def
            .get("display_name")
            .and_then(Value::as_str)
            .unwrap_or(table_name);
        parts.push(format!("[{index}:{display}]"));
        let columns = table_def
            .get("columns")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        for (column_index, column) in columns.iter().enumerate() {
            let key = column
                .get("key")
                .and_then(Value::as_str)
                .unwrap_or_default();
            let name = column
                .get("name")
                .and_then(Value::as_str)
                .unwrap_or_default();
            let desc = column
                .get("description")
                .and_then(Value::as_str)
                .unwrap_or_default();
            parts.push(format!("  [列{column_index}] {key} ({name}): {desc}"));
        }
        if let Some(rules) = table_def.get("rules").and_then(Value::as_object) {
            let mut rule_lines = Vec::new();
            for rule_key in ["init", "insert", "update", "delete"] {
                if let Some(rule_text) = rules
                    .get(rule_key)
                    .and_then(Value::as_str)
                    .filter(|value| !value.is_empty())
                {
                    rule_lines.push(format!("  {rule_key}: {rule_text}"));
                }
            }
            if !rule_lines.is_empty() {
                parts.push("填表规则:".to_string());
                parts.extend(rule_lines);
            }
        }
        if let Some(checks) = table_def
            .get("checks")
            .and_then(Value::as_str)
            .filter(|value| !value.is_empty())
        {
            parts.push(format!("检查: {checks}"));
        }
        let records = memory_data.get(table_name).cloned().unwrap_or_default();
        if records.is_empty() {
            parts.push("(该表格为空，请进行初始化。)".to_string());
        } else {
            for (row_index, record) in records.iter().enumerate() {
                parts.push(format!(
                    "Row {row_index}: {}",
                    Value::Object(record_to_coat_row(record, &columns))
                ));
            }
        }
        parts.push(String::new());
    }
    parts.join("\n")
}

fn build_user_context_text(user_context: &TableFillUserContext, character_name: &str) -> String {
    let user_name = if user_context.username.trim().is_empty() {
        "用户"
    } else {
        user_context.username.trim()
    };
    let character_name = if character_name.trim().is_empty() {
        "角色"
    } else {
        character_name.trim()
    };
    let mut lines = vec![
        format!("当前会话绑定人设用户名：{user_name}"),
        format!("当前会话绑定角色名：{character_name}"),
    ];
    if !user_context.persona.trim().is_empty() {
        lines.push(format!("人设个性：{}", user_context.persona.trim()));
    }
    if !user_context.signature.trim().is_empty() {
        lines.push(format!("人设签名：{}", user_context.signature.trim()));
    }
    if !user_context.birthday.trim().is_empty() {
        lines.push(format!("人设生日：{}", user_context.birthday.trim()));
    }
    lines.push(format!(
        "写作硬规则：涉及双方互动的记忆文本必须使用“{user_name}”与“{character_name}”作为主体，不得使用“User”或“用户”等泛称。"
    ));
    lines.join("\n")
}

fn build_coat_vars(
    messages: &[TableFillConversationMessage],
    memory_data: &BTreeMap<String, Vec<Value>>,
    target_tables: &[String],
    character_name: &str,
    table_scheme_tables: Option<&Value>,
    user_context: &TableFillUserContext,
) -> BTreeMap<&'static str, String> {
    let conversation = messages
        .iter()
        .map(|message| format!("[{}] {}", message.role, message.content))
        .collect::<Vec<_>>()
        .join("\n");
    let user_name = if user_context.username.trim().is_empty() {
        "用户".to_string()
    } else {
        user_context.username.trim().to_string()
    };
    BTreeMap::from([
        (
            "{{table_data}}",
            build_coat_table_data(target_tables, memory_data, table_scheme_tables),
        ),
        ("{{conversation}}", conversation),
        (
            "{{user_profile}}",
            build_user_context_text(user_context, character_name),
        ),
        ("{{user_name}}", user_name),
        ("{{character_extra}}", String::new()),
        ("{{extension}}", String::new()),
    ])
}

fn replace_magic_vars(text: &str, values: &BTreeMap<&'static str, String>) -> String {
    let mut rendered = text.to_string();
    for (key, value) in values {
        rendered = rendered.replace(key, value);
    }
    for (legacy, key) in [
        ("$0", "{{table_data}}"),
        ("$1", "{{conversation}}"),
        ("$U", "{{user_profile}}"),
        ("$4", "{{character_extra}}"),
        ("$8", "{{extension}}"),
    ] {
        if let Some(value) = values.get(key) {
            rendered = rendered.replace(legacy, value);
        }
    }
    rendered
}

fn has_magic_vars(text: &str) -> bool {
    text.contains("{{")
        || ["$0", "$1", "$U", "$4", "$8"]
            .iter()
            .any(|needle| text.contains(needle))
}

fn substitute_fill_prompt_vars(
    text: &str,
    character_name: &str,
    table_desc: &str,
    magic_vars: Option<&BTreeMap<&'static str, String>>,
) -> String {
    let rendered = magic_vars
        .map(|vars| replace_magic_vars(text, vars))
        .unwrap_or_else(|| text.to_string());
    rendered
        .replace("{character_name}", character_name)
        .replace("{table_desc}", table_desc)
}

fn build_legacy_user_context(
    messages: &[TableFillConversationMessage],
    memory_data: &BTreeMap<String, Vec<Value>>,
    target_tables: &[String],
) -> String {
    let mut parts = Vec::new();
    if !messages.is_empty() {
        parts.push("## 近期对话记录".to_string());
        for message in messages {
            parts.push(format!("[{}] {}", message.role, message.content));
        }
    }
    parts.push("\n## 当前记忆数据".to_string());
    for table_name in target_tables {
        let records = memory_data.get(table_name).cloned().unwrap_or_default();
        parts.push(format!("\n### {table_name}"));
        if records.is_empty() {
            parts.push("(空)".to_string());
        } else {
            parts.push(serde_json::to_string_pretty(&records).unwrap_or_else(|_| "[]".to_string()));
        }
    }
    parts.push("\n请分析以上信息，生成需要执行的记忆表格操作指令。".to_string());
    parts.join("\n")
}

fn build_fill_prompt_messages(
    character_name: &str,
    messages: &[TableFillConversationMessage],
    memory_data: &BTreeMap<String, Vec<Value>>,
    target_tables: &[String],
    prompt_text: &str,
    blocks: &[TableFillSchemeBlockResponse],
    table_scheme_tables: Option<&Value>,
    user_context: &TableFillUserContext,
) -> Vec<TableFillPromptMessage> {
    let table_desc = build_table_desc(target_tables, table_scheme_tables);
    let enabled_blocks = blocks
        .iter()
        .filter(|block| block.enabled)
        .collect::<Vec<_>>();
    if !enabled_blocks.is_empty() {
        let has_coat_placeholders = enabled_blocks
            .iter()
            .any(|block| has_magic_vars(&block.content));
        let magic_vars = has_coat_placeholders.then(|| {
            build_coat_vars(
                messages,
                memory_data,
                target_tables,
                character_name,
                table_scheme_tables,
                user_context,
            )
        });
        let mut rendered = enabled_blocks
            .into_iter()
            .map(|block| TableFillPromptMessage {
                role: block.role.clone(),
                content: substitute_fill_prompt_vars(
                    &block.content,
                    character_name,
                    &table_desc,
                    magic_vars.as_ref(),
                ),
            })
            .collect::<Vec<_>>();
        if !has_coat_placeholders {
            rendered.push(TableFillPromptMessage {
                role: "user".to_string(),
                content: build_legacy_user_context(messages, memory_data, target_tables),
            });
        }
        return rendered;
    }

    vec![
        TableFillPromptMessage {
            role: "system".to_string(),
            content: substitute_fill_prompt_vars(prompt_text, character_name, &table_desc, None),
        },
        TableFillPromptMessage {
            role: "user".to_string(),
            content: build_legacy_user_context(messages, memory_data, target_tables),
        },
    ]
}

fn render_table_fill_text_prompt(messages: &[TableFillPromptMessage]) -> String {
    messages
        .iter()
        .filter_map(|message| {
            let content = message.content.trim();
            (!content.is_empty()).then(|| format!("[{}]\n{content}", message.role))
        })
        .collect::<Vec<_>>()
        .join("\n\n")
}

fn normalize_cache_prompt_tokens(
    prompt_tokens: u32,
    cache_write_prompt_tokens: u32,
    cache_read_prompt_tokens: u32,
) -> (u32, u32) {
    if prompt_tokens == 0 {
        return (0, 0);
    }
    let normalized_write = cache_write_prompt_tokens.min(prompt_tokens);
    let remaining_prompt = prompt_tokens.saturating_sub(normalized_write);
    let normalized_read = cache_read_prompt_tokens.min(remaining_prompt);
    (normalized_write, normalized_read)
}

fn calculate_estimated_cost(
    prompt_tokens: u32,
    cache_write_prompt_tokens: u32,
    cache_read_prompt_tokens: u32,
    completion_tokens: u32,
    pricing: &Pricing,
) -> f64 {
    let (normalized_write, normalized_read) = normalize_cache_prompt_tokens(
        prompt_tokens,
        cache_write_prompt_tokens,
        cache_read_prompt_tokens,
    );
    let regular_prompt_tokens = prompt_tokens
        .saturating_sub(normalized_write)
        .saturating_sub(normalized_read);
    let prompt_cost = (f64::from(regular_prompt_tokens) * pricing.input_price_per_million
        + f64::from(normalized_write) * pricing.cache_write_input_price_per_million
        + f64::from(normalized_read) * pricing.cache_read_input_price_per_million)
        / 1_000_000.0;
    let completion_cost =
        (f64::from(completion_tokens) * pricing.output_price_per_million) / 1_000_000.0;
    prompt_cost + completion_cost
}

fn encryption_key_from_state(state: &AppState) -> Result<String, ApiError> {
    state
        .encryption_key_b64
        .clone()
        .ok_or_else(|| ApiError::internal("ENCRYPTION_KEY is not configured"))
}

#[derive(Debug, Error)]
enum TableFillTokenUsageInsertError {
    #[error("{field} is out of range")]
    OutOfRange { field: &'static str },
    #[error("database write failed: {source}")]
    Database {
        #[source]
        source: sqlx::Error,
    },
}

fn token_i32(value: u32, field: &'static str) -> Result<i32, TableFillTokenUsageInsertError> {
    i32::try_from(value).map_err(|_| TableFillTokenUsageInsertError::OutOfRange { field })
}

async fn insert_token_usage(
    pool: &PgPool,
    usage: &TokenUsageLedgerWrite,
) -> Result<(), TableFillTokenUsageInsertError> {
    sqlx::query(
        "INSERT INTO token_usage_ledger \
         (id, user_id, conversation_id, model_preset_id, provider, model, task_type, \
          prompt_tokens, cache_write_prompt_tokens, cache_read_prompt_tokens, \
          completion_tokens, total_tokens, estimated_cost, has_split_cache_tokens) \
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, TRUE)",
    )
    .bind(Uuid::new_v4())
    .bind(usage.user_id)
    .bind(usage.conversation_id)
    .bind(usage.model_preset_id)
    .bind(&usage.provider)
    .bind(&usage.model)
    .bind(&usage.task_type)
    .bind(token_i32(usage.prompt_tokens, "prompt_tokens")?)
    .bind(token_i32(
        usage.cache_write_prompt_tokens,
        "cache_write_prompt_tokens",
    )?)
    .bind(token_i32(
        usage.cache_read_prompt_tokens,
        "cache_read_prompt_tokens",
    )?)
    .bind(token_i32(usage.completion_tokens, "completion_tokens")?)
    .bind(token_i32(usage.total_tokens, "total_tokens")?)
    .bind(usage.estimated_cost)
    .execute(pool)
    .await
    .map(|_| ())
    .map_err(|source| TableFillTokenUsageInsertError::Database { source })
}

fn table_fill_token_usage_outcome<E>(result: Result<(), E>) -> (bool, Vec<String>) {
    match result {
        Ok(()) => (true, Vec::new()),
        Err(_) => (
            false,
            vec![TABLE_FILL_TOKEN_USAGE_LEDGER_WARNING.to_string()],
        ),
    }
}

fn table_fill_response<E>(
    thought: Option<String>,
    instructions: Vec<TableFillInstruction>,
    token_usage_result: Result<(), E>,
) -> TableFillResponse {
    let (token_usage_recorded, warnings) = table_fill_token_usage_outcome(token_usage_result);
    TableFillResponse {
        thought,
        instructions,
        token_usage_recorded,
        warnings,
    }
}

fn token_usage_from_text_execution(
    user_id: Uuid,
    conversation_id: Option<Uuid>,
    execution: &ExecutedTextRuntime,
) -> TokenUsageLedgerWrite {
    let pricing = &execution.resolved.pricing;
    TokenUsageLedgerWrite {
        user_id,
        conversation_id,
        model_preset_id: pricing.model_preset_id,
        provider: execution.response.provider.clone(),
        model: execution.response.model.clone(),
        task_type: "table_fill".to_string(),
        prompt_tokens: execution.response.prompt_tokens,
        cache_write_prompt_tokens: execution.response.cache_write_prompt_tokens,
        cache_read_prompt_tokens: execution.response.cache_read_prompt_tokens,
        completion_tokens: execution.response.completion_tokens,
        total_tokens: execution.response.total_tokens,
        estimated_cost: calculate_estimated_cost(
            execution.response.prompt_tokens,
            execution.response.cache_write_prompt_tokens,
            execution.response.cache_read_prompt_tokens,
            execution.response.completion_tokens,
            &pricing.pricing,
        ),
    }
}

async fn execute_table_fill_text_runtime(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    prompt: &str,
    temperature: f64,
) -> Result<ExecutedTextRuntime, ApiError> {
    let encryption_key = encryption_key_from_state(state)?;
    let runtime_request = SqlxTextRuntimeResolver::new(pool.clone())
        .resolve_for_user_task(user_id, "table_fill")
        .await
        .map_err(|_| ApiError::internal("Table fill generation failed"))?;
    let resolved = resolve_text_runtime_request(
        runtime_request,
        &encryption_key,
        state.openai_compat_litellm_enabled,
    )
    .map_err(|_| ApiError::internal("Table fill generation failed"))?;

    execute_text_runtime(
        &Client::new(),
        resolved,
        prompt,
        DEFAULT_TABLE_FILL_MAX_TOKENS,
        temperature,
        None,
        false,
    )
    .await
    .map_err(|_| ApiError::internal("Table fill generation failed"))
}

struct LiveMemoryTableFillEmbeddingGateway {
    resolver: SqlxEmbeddingRuntimeResolver,
    client: Client,
    encryption_key_b64: String,
    openai_compat_litellm_enabled: bool,
}

#[async_trait]
impl MemoryTableFillEmbeddingGateway for LiveMemoryTableFillEmbeddingGateway {
    async fn embed_text(
        &self,
        request: &MemoryTableFillEmbeddingGatewayRequest,
    ) -> Result<MemoryTableFillEmbeddingGatewayResponse, MemoryTableFillEmbeddingRuntimeError> {
        let mut runtime_request = self
            .resolver
            .resolve_for_user(request.user_id)
            .await
            .map_err(|error| MemoryTableFillEmbeddingRuntimeError::Gateway(error.to_string()))?;
        runtime_request.character_id = request.character_id;

        let resolved = resolve_embedding_runtime_request(
            runtime_request,
            &self.encryption_key_b64,
            self.openai_compat_litellm_enabled,
        )
        .map_err(|error| MemoryTableFillEmbeddingRuntimeError::Gateway(error.to_string()))?;
        let provider = resolved.provider.clone();
        let model = resolved.model.clone();
        let pricing = resolved.pricing.clone();

        let ExecutedEmbeddingRuntime { response, .. } =
            execute_embedding_runtime(&self.client, resolved, &request.text)
                .await
                .map_err(|error| {
                    MemoryTableFillEmbeddingRuntimeError::Gateway(error.to_string())
                })?;
        let estimated_cost = calculate_estimated_cost(
            response.prompt_tokens,
            0,
            response.cache_read_prompt_tokens,
            0,
            &pricing.pricing,
        );

        Ok(MemoryTableFillEmbeddingGatewayResponse {
            provider,
            model,
            model_preset_id: pricing.model_preset_id,
            vector: response.vector,
            prompt_tokens: response.prompt_tokens,
            cache_write_prompt_tokens: 0,
            cache_read_prompt_tokens: response.cache_read_prompt_tokens,
            completion_tokens: 0,
            total_tokens: response.total_tokens,
            estimated_cost,
        })
    }
}

fn table_fill_instruction_from_plan(
    instruction: MemoryTableFillInstructionPlan,
) -> TableFillInstruction {
    TableFillInstruction {
        op: instruction.op,
        table: instruction.table,
        record_id: instruction.record_id,
        data: Some(instruction.data),
    }
}

fn table_fill_instruction_to_plan(
    instruction: TableFillInstruction,
) -> MemoryTableFillInstructionPlan {
    MemoryTableFillInstructionPlan {
        op: instruction.op,
        table: instruction.table,
        record_id: instruction.record_id,
        data: instruction.data.unwrap_or_default(),
    }
}

fn table_fill_result_from_runtime(result: MemoryTableFillInstructionResult) -> InstructionResult {
    InstructionResult {
        index: result.index,
        success: result.success,
        error: result.error,
        record_id: result.record_id,
    }
}

fn table_fill_column_descriptors(
    table_scheme_tables: Option<&Value>,
    table_name: &str,
) -> Vec<MemoryTableFillColumnDescriptor> {
    table_columns(table_scheme_tables, table_name)
        .into_iter()
        .enumerate()
        .filter_map(|(index, column)| {
            let object = column.as_object()?;
            let key = object
                .get("key")
                .and_then(Value::as_str)
                .map(ToOwned::to_owned)
                .unwrap_or_else(|| format!("col_{index}"));
            let typed_field = object
                .get("typed_field")
                .and_then(Value::as_str)
                .filter(|value| !value.is_empty())
                .map(ToOwned::to_owned);
            Some(MemoryTableFillColumnDescriptor { key, typed_field })
        })
        .collect()
}

fn table_fill_parser_context(
    valid_names: &BTreeSet<String>,
    target_tables: &[String],
    row_id_map: BTreeMap<String, Vec<Uuid>>,
    column_maps: BTreeMap<String, Vec<MemoryTableFillColumnDescriptor>>,
) -> MemoryTableFillResponseParserContext {
    MemoryTableFillResponseParserContext {
        valid_tables: valid_names.iter().cloned().collect(),
        builtin_tables: BUILTIN_TABLE_NAMES
            .iter()
            .map(|value| (*value).to_string())
            .collect(),
        table_index_map: target_tables
            .iter()
            .enumerate()
            .map(|(index, table)| (index, table.clone()))
            .collect(),
        row_id_map,
        column_maps,
    }
}

fn validate_table_fill_apply_instruction(
    instruction: &TableFillInstruction,
) -> Result<(), ApiError> {
    validate_memory_record_table_name(&instruction.table)?;
    if !matches!(instruction.op.as_str(), "insert" | "update" | "delete") {
        return Err(ApiError::unprocessable(
            "op must be one of insert, update, or delete",
        ));
    }
    Ok(())
}

fn table_fill_embedding_candidates(
    instructions: &[MemoryTableFillInstructionPlan],
    results: &[MemoryTableFillInstructionResult],
) -> Vec<MemoryTableFillEmbeddingCandidate> {
    instructions
        .iter()
        .zip(results.iter())
        .enumerate()
        .filter_map(|(index, (instruction, result))| {
            (matches!(
                instruction.table.as_str(),
                "characters" | "tasks" | "events"
            ) && matches!(instruction.op.as_str(), "insert" | "update")
                && result.success
                && result.record_id.is_some())
            .then(|| MemoryTableFillEmbeddingCandidate {
                index,
                op: instruction.op.clone(),
                table: instruction.table.clone(),
                record_id: result.record_id,
                typed_fields: result.typed_fields.clone(),
            })
        })
        .collect()
}

fn table_fill_embedding_config_errors(
    candidates: &[MemoryTableFillEmbeddingCandidate],
    error: &str,
) -> Vec<MemoryTableFillEmbeddingInstructionResult> {
    candidates
        .iter()
        .map(|candidate| MemoryTableFillEmbeddingInstructionResult {
            index: candidate.index,
            table: candidate.table.clone(),
            record_id: candidate.record_id,
            status: "embedding_error".to_string(),
            embedding_dim: None,
            token_usage_recorded: false,
            embedding_written: false,
            error: Some(error.to_string()),
            warnings: Vec::new(),
        })
        .collect()
}

fn table_fill_apply_result(
    results: Vec<MemoryTableFillInstructionResult>,
    embedding_results: Vec<MemoryTableFillEmbeddingInstructionResult>,
) -> TableFillApplyResult {
    let has_error = results.iter().any(|result| !result.success)
        || embedding_results
            .iter()
            .any(|result| result.status == "embedding_error");

    TableFillApplyResult {
        status: if has_error { "partial_error" } else { "ok" }.to_string(),
        results: results
            .into_iter()
            .map(table_fill_result_from_runtime)
            .collect(),
        embedding_results,
    }
}

fn validate_table_scheme_name(name: &str) -> Result<(), ApiError> {
    let len = name.chars().count();
    if (1..=100).contains(&len) {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "name must be between 1 and 100 characters",
        ))
    }
}

fn validate_table_scheme_tables(tables: &Value) -> Result<(), ApiError> {
    if tables.is_object() {
        Ok(())
    } else {
        Err(ApiError::unprocessable("tables must be an object"))
    }
}

fn validate_table_fill_scheme_name(name: &str) -> Result<(), ApiError> {
    let len = name.chars().count();
    if (1..=100).contains(&len) {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "name must be between 1 and 100 characters",
        ))
    }
}

fn validate_table_fill_scheme_temperature(temperature: f64) -> Result<(), ApiError> {
    if temperature.is_finite() && (0.0..=2.0).contains(&temperature) {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "temperature must be between 0.0 and 2.0",
        ))
    }
}

fn validate_table_fill_block_role(role: &str) -> Result<(), ApiError> {
    if ALLOWED_TABLE_FILL_BLOCK_ROLES.contains(&role) {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "role must be one of system, user, assistant",
        ))
    }
}

fn validate_table_fill_block_title(title: &str) -> Result<(), ApiError> {
    let len = title.chars().count();
    if (1..=100).contains(&len) {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "title must be between 1 and 100 characters",
        ))
    }
}

fn validate_auto_fill_context_depth(value: i32) -> Result<(), ApiError> {
    if (1..=200).contains(&value) {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "context_depth must be between 1 and 200",
        ))
    }
}

fn validate_auto_fill_update_frequency(value: i32) -> Result<(), ApiError> {
    if (1..=100).contains(&value) {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "update_frequency must be between 1 and 100",
        ))
    }
}

fn validate_table_auto_fill_config(
    table_name: &str,
    config: &TableAutoFillConfig,
) -> Result<(), ApiError> {
    if let Some(context_depth) = config.context_depth {
        validate_auto_fill_context_depth(context_depth).map_err(|_| {
            ApiError::unprocessable(format!(
                "table_configs.{table_name}.context_depth must be between 1 and 200"
            ))
        })?;
    }
    if let Some(update_frequency) = config.update_frequency {
        validate_auto_fill_update_frequency(update_frequency).map_err(|_| {
            ApiError::unprocessable(format!(
                "table_configs.{table_name}.update_frequency must be between 1 and 100"
            ))
        })?;
    }
    Ok(())
}

fn validate_auto_fill_config_upsert(body: &AutoFillConfigUpsertRequest) -> Result<(), ApiError> {
    validate_auto_fill_context_depth(body.context_depth)?;
    validate_auto_fill_update_frequency(body.update_frequency)?;
    for (table_name, config) in &body.table_configs {
        validate_table_auto_fill_config(table_name, config)?;
    }
    Ok(())
}

fn map_auto_fill_config_ownership_error(
    error: MemoryTableFillAutoConfigPreflightError,
) -> ApiError {
    match error {
        MemoryTableFillAutoConfigPreflightError::CharacterNotFound
        | MemoryTableFillAutoConfigPreflightError::SchemeNotFound
        | MemoryTableFillAutoConfigPreflightError::TableSchemeNotFound => {
            ApiError::not_found(error.public_message())
        }
        MemoryTableFillAutoConfigPreflightError::InvalidContextDepth
        | MemoryTableFillAutoConfigPreflightError::InvalidUpdateFrequency
        | MemoryTableFillAutoConfigPreflightError::InvalidTableConfigs
        | MemoryTableFillAutoConfigPreflightError::InvalidTableConfigValue(_) => {
            ApiError::unprocessable(error.public_message())
        }
        MemoryTableFillAutoConfigPreflightError::Database(_) => {
            ApiError::internal(error.public_message())
        }
    }
}

fn normalize_auto_fill_table_configs(
    mut table_configs: BTreeMap<String, TableAutoFillConfig>,
) -> BTreeMap<String, TableAutoFillConfig> {
    let chat_config =
        table_configs
            .entry("chat_summaries".to_string())
            .or_insert(TableAutoFillConfig {
                enabled: true,
                context_depth: None,
                update_frequency: None,
            });
    chat_config.enabled = true;
    table_configs
}

fn table_configs_from_json(raw: Value) -> Result<BTreeMap<String, TableAutoFillConfig>, ApiError> {
    match raw {
        Value::Null => Ok(BTreeMap::new()),
        Value::Object(map) => map
            .into_iter()
            .map(|(table_name, value)| {
                let config = match value {
                    Value::Object(config) => {
                        let enabled = config
                            .get("enabled")
                            .and_then(Value::as_bool)
                            .unwrap_or(true);
                        let context_depth = config
                            .get("context_depth")
                            .and_then(Value::as_i64)
                            .and_then(|value| i32::try_from(value).ok());
                        let update_frequency = config
                            .get("update_frequency")
                            .and_then(Value::as_i64)
                            .and_then(|value| i32::try_from(value).ok());
                        TableAutoFillConfig {
                            enabled,
                            context_depth,
                            update_frequency,
                        }
                    }
                    _ => TableAutoFillConfig {
                        enabled: true,
                        context_depth: None,
                        update_frequency: None,
                    },
                };
                validate_table_auto_fill_config(&table_name, &config)?;
                Ok((table_name, config))
            })
            .collect(),
        _ => Err(ApiError::internal(
            "Failed to parse auto-fill table configs",
        )),
    }
}

fn table_configs_to_json(table_configs: BTreeMap<String, TableAutoFillConfig>) -> Value {
    Value::Object(
        table_configs
            .into_iter()
            .map(|(table_name, config)| {
                let mut value = serde_json::Map::new();
                value.insert("enabled".to_string(), json!(config.enabled));
                value.insert("context_depth".to_string(), json!(config.context_depth));
                value.insert(
                    "update_frequency".to_string(),
                    json!(config.update_frequency),
                );
                (table_name, Value::Object(value))
            })
            .collect(),
    )
}

fn validate_table_fill_block_create(
    block: &TableFillSchemeBlockCreateRequest,
) -> Result<(), ApiError> {
    validate_table_fill_block_role(&block.role)?;
    validate_table_fill_block_title(&block.title)
}

fn validate_table_fill_block_update(
    block: &TableFillSchemeBlockUpdateRequest,
) -> Result<(), ApiError> {
    if let Some(role) = block.role.as_deref() {
        validate_table_fill_block_role(role)?;
    }
    if let Some(title) = block.title.as_deref() {
        validate_table_fill_block_title(title)?;
    }
    Ok(())
}

fn validate_memory_record_table_name(table_name: &str) -> Result<(), ApiError> {
    let mut chars = table_name.chars();
    let Some(first) = chars.next() else {
        return Err(ApiError::bad_request("Invalid table name format: "));
    };
    if table_name.chars().count() > 100
        || !(first == '_' || first.is_ascii_alphabetic())
        || !chars.all(|ch| ch == '_' || ch.is_ascii_alphanumeric())
    {
        return Err(ApiError::bad_request(format!(
            "Invalid table name format: {table_name}"
        )));
    }
    Ok(())
}

fn validated_record_limit(limit: Option<i64>) -> Result<i64, ApiError> {
    let value = limit.unwrap_or(20);
    if (1..=9999).contains(&value) {
        Ok(value)
    } else {
        Err(ApiError::unprocessable("limit must be between 1 and 9999"))
    }
}

fn validated_record_offset(offset: Option<i64>) -> Result<i64, ApiError> {
    let value = offset.unwrap_or(0);
    if value >= 0 {
        Ok(value)
    } else {
        Err(ApiError::unprocessable(
            "offset must be greater than or equal to 0",
        ))
    }
}

fn request_object(body: Value) -> Result<serde_json::Map<String, Value>, ApiError> {
    match body {
        Value::Object(map) => Ok(map),
        _ => Err(ApiError::unprocessable("request body must be an object")),
    }
}

fn parse_content(map: &serde_json::Map<String, Value>) -> Result<Value, ApiError> {
    match map.get("content") {
        None => Ok(json!({})),
        Some(Value::Object(_)) => Ok(map.get("content").cloned().unwrap_or_else(|| json!({}))),
        Some(_) => Err(ApiError::unprocessable("content must be an object")),
    }
}

fn parse_expected_version(map: &serde_json::Map<String, Value>) -> Result<i32, ApiError> {
    let Some(value) = map.get("expected_version") else {
        return Err(ApiError::unprocessable("expected_version is required"));
    };
    let Some(raw) = value.as_i64() else {
        return Err(ApiError::unprocessable(
            "expected_version must be an integer",
        ));
    };
    i32::try_from(raw).map_err(|_| ApiError::unprocessable("expected_version is out of range"))
}

fn optional_string_field(
    map: &serde_json::Map<String, Value>,
    field: &str,
) -> Result<FieldPatch<String>, ApiError> {
    match map.get(field) {
        None => Ok(FieldPatch::Absent),
        Some(Value::Null) => Ok(FieldPatch::Present(None)),
        Some(Value::String(value)) => Ok(FieldPatch::Present(Some(value.clone()))),
        Some(_) => Err(ApiError::unprocessable(format!("{field} must be a string"))),
    }
}

fn parse_datetime_string(value: &str) -> Result<DateTime<Utc>, ApiError> {
    if let Ok(dt) = DateTime::parse_from_rfc3339(value) {
        return Ok(dt.with_timezone(&Utc));
    }
    if let Ok(dt) = NaiveDateTime::parse_from_str(value, "%Y-%m-%dT%H:%M:%S%.f") {
        return Ok(DateTime::<Utc>::from_naive_utc_and_offset(dt, Utc));
    }
    Err(ApiError::unprocessable("datetime must be ISO 8601"))
}

fn optional_datetime_field(
    map: &serde_json::Map<String, Value>,
    field: &str,
) -> Result<FieldPatch<DateTime<Utc>>, ApiError> {
    match map.get(field) {
        None => Ok(FieldPatch::Absent),
        Some(Value::Null) => Ok(FieldPatch::Present(None)),
        Some(Value::String(value)) => Ok(FieldPatch::Present(Some(parse_datetime_string(value)?))),
        Some(_) => Err(ApiError::unprocessable(format!(
            "{field} must be an ISO 8601 datetime"
        ))),
    }
}

fn optional_uuid_field(
    map: &serde_json::Map<String, Value>,
    field: &str,
) -> Result<FieldPatch<Uuid>, ApiError> {
    match map.get(field) {
        None => Ok(FieldPatch::Absent),
        Some(Value::Null) => Ok(FieldPatch::Present(None)),
        Some(Value::String(value)) => Uuid::parse_str(value)
            .map(|uuid| FieldPatch::Present(Some(uuid)))
            .map_err(|_| ApiError::unprocessable(format!("{field} must be a UUID"))),
        Some(_) => Err(ApiError::unprocessable(format!("{field} must be a UUID"))),
    }
}

fn optional_i32_field(
    map: &serde_json::Map<String, Value>,
    field: &str,
) -> Result<FieldPatch<i32>, ApiError> {
    match map.get(field) {
        None => Ok(FieldPatch::Absent),
        Some(Value::Null) => Ok(FieldPatch::Present(None)),
        Some(value) => {
            let Some(raw) = value.as_i64() else {
                return Err(ApiError::unprocessable(format!(
                    "{field} must be an integer"
                )));
            };
            i32::try_from(raw)
                .map(|value| FieldPatch::Present(Some(value)))
                .map_err(|_| ApiError::unprocessable(format!("{field} is out of range")))
        }
    }
}

fn parse_memory_record_typed_patch(
    map: &serde_json::Map<String, Value>,
) -> Result<MemoryRecordTypedPatch, ApiError> {
    Ok(MemoryRecordTypedPatch {
        name: optional_string_field(map, "name")?,
        relationship: optional_string_field(map, "relationship")?,
        description: optional_string_field(map, "description")?,
        recent_dynamics: optional_string_field(map, "recent_dynamics")?,
        title: optional_string_field(map, "title")?,
        status: optional_string_field(map, "status")?,
        summary: optional_string_field(map, "summary")?,
        source_date: optional_datetime_field(map, "source_date")?,
        event_date: optional_datetime_field(map, "event_date")?,
        recent_life_track: optional_string_field(map, "recent_life_track")?,
        conversation_id: optional_uuid_field(map, "conversation_id")?,
        turn_start: optional_i32_field(map, "turn_start")?,
        turn_end: optional_i32_field(map, "turn_end")?,
    })
}

fn push_allowed_update_fields<'a>(
    separated: &mut sqlx::query_builder::Separated<'_, 'a, Postgres, &str>,
    table: MemoryRecordTable,
    patch: &'a MemoryRecordTypedPatch,
) {
    if table.allows_field("recent_life_track") {
        if let FieldPatch::Present(value) = &patch.recent_life_track {
            separated
                .push("recent_life_track = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("name") {
        if let FieldPatch::Present(value) = &patch.name {
            separated
                .push("name = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("relationship") {
        if let FieldPatch::Present(value) = &patch.relationship {
            separated
                .push("relationship = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("description") {
        if let FieldPatch::Present(value) = &patch.description {
            separated
                .push("description = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("recent_dynamics") {
        if let FieldPatch::Present(value) = &patch.recent_dynamics {
            separated
                .push("recent_dynamics = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("title") {
        if let FieldPatch::Present(value) = &patch.title {
            separated
                .push("title = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("status") {
        if let FieldPatch::Present(value) = &patch.status {
            separated
                .push("status = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("summary") {
        if let FieldPatch::Present(value) = &patch.summary {
            separated
                .push("summary = ")
                .push_bind_unseparated(value.clone());
        }
    }
    if table.allows_field("source_date") {
        if let FieldPatch::Present(value) = &patch.source_date {
            separated
                .push("source_date = ")
                .push_bind_unseparated(*value);
        }
    }
    if table.allows_field("event_date") {
        if let FieldPatch::Present(value) = &patch.event_date {
            separated
                .push("event_date = ")
                .push_bind_unseparated(*value);
        }
    }
    if table.allows_field("conversation_id") {
        if let FieldPatch::Present(value) = &patch.conversation_id {
            separated
                .push("conversation_id = ")
                .push_bind_unseparated(*value);
        }
    }
    if table.allows_field("turn_start") {
        if let FieldPatch::Present(value) = &patch.turn_start {
            separated
                .push("turn_start = ")
                .push_bind_unseparated(*value);
        }
    }
    if table.allows_field("turn_end") {
        if let FieldPatch::Present(value) = &patch.turn_end {
            separated.push("turn_end = ").push_bind_unseparated(*value);
        }
    }
}

async fn fetch_table_scheme(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    scheme_id: Uuid,
    user_id: Uuid,
) -> Result<Option<TableSchemeRow>, ApiError> {
    sqlx::query(table_scheme_by_id_query())
        .bind(scheme_id)
        .bind(user_id)
        .fetch_optional(executor)
        .await
        .map(|row| row.map(table_scheme_row_from_pg))
        .map_err(|_| ApiError::internal("Failed to load table scheme"))
}

async fn fetch_table_fill_scheme(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    scheme_id: Uuid,
    user_id: Uuid,
) -> Result<Option<TableFillSchemeRow>, ApiError> {
    sqlx::query(table_fill_scheme_by_id_query())
        .bind(scheme_id)
        .bind(user_id)
        .fetch_optional(executor)
        .await
        .map(|row| row.map(table_fill_scheme_row_from_pg))
        .map_err(|_| ApiError::internal("Failed to load table fill scheme"))
}

async fn fetch_table_fill_scheme_response(
    pool: &PgPool,
    scheme_id: Uuid,
    user_id: Uuid,
) -> Result<TableFillSchemeResponse, ApiError> {
    let row = fetch_table_fill_scheme(pool, scheme_id, user_id)
        .await?
        .ok_or_else(|| ApiError::not_found("Scheme not found"))?;
    response_from_table_fill_scheme_row(row)
}

async fn fetch_table_fill_scheme_block_response(
    pool: &PgPool,
    block_id: Uuid,
    user_id: Uuid,
) -> Result<TableFillSchemeBlockResponse, ApiError> {
    let row = sqlx::query(table_fill_scheme_block_by_id_query())
        .bind(block_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load table fill scheme block"))?
        .ok_or_else(|| ApiError::not_found("Block not found"))?;
    Ok(table_fill_scheme_block_response_from_pg(row))
}

async fn load_character_name(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<String, ApiError> {
    sqlx::query_scalar("SELECT name FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1")
        .bind(character_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load character"))?
        .ok_or_else(|| ApiError::not_found("Ai Character not found"))
}

async fn load_table_fill_table_scheme_tables(
    pool: &PgPool,
    user_id: Uuid,
    table_scheme_id: Option<Uuid>,
) -> Result<Option<Value>, ApiError> {
    if let Some(scheme_id) = table_scheme_id {
        return Ok(fetch_table_scheme(pool, scheme_id, user_id)
            .await?
            .map(|row| row.tables));
    }

    ensure_default_table_scheme(pool, user_id).await?;
    let row = sqlx::query(system_table_schemes_query())
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load default table scheme"))?;
    Ok(row.map(table_scheme_row_from_pg).map(|row| row.tables))
}

async fn load_table_fill_scheme_blocks_and_temperature(
    pool: &PgPool,
    user_id: Uuid,
    scheme_id: Option<Uuid>,
    prompt_text: Option<String>,
) -> Result<(Vec<TableFillSchemeBlockResponse>, String, f64), ApiError> {
    let custom_prompt = prompt_text
        .as_deref()
        .filter(|value| !value.is_empty())
        .map(ToOwned::to_owned);
    let default_prompt = || default_table_fill_prompt_template();

    let Some(scheme_id) = scheme_id.filter(|_| custom_prompt.is_none()) else {
        return Ok((
            Vec::new(),
            custom_prompt.unwrap_or(default_prompt()?),
            DEFAULT_TABLE_FILL_SCHEME_TEMPERATURE,
        ));
    };

    let scheme = fetch_table_fill_scheme(pool, scheme_id, user_id)
        .await?
        .ok_or_else(|| ApiError::not_found("Scheme not found"))?;
    let response = response_from_table_fill_scheme_row(scheme)?;
    if !response.blocks.is_empty() {
        return Ok((response.blocks, response.prompt_text, response.temperature));
    }

    let prompt = if response.prompt_text.is_empty() {
        default_prompt()?
    } else {
        response.prompt_text
    };
    Ok((Vec::new(), prompt, response.temperature))
}

async fn load_table_fill_bound_profile_id(
    pool: &PgPool,
    user_id: Uuid,
    conversation_id: Option<Uuid>,
) -> Result<Option<Uuid>, ApiError> {
    let Some(conversation_id) = conversation_id else {
        return Ok(None);
    };
    let profile_id = sqlx::query_scalar::<_, Option<Uuid>>(table_fill_bound_profile_query())
        .bind(conversation_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation profile"))?;
    require_owned_table_fill_conversation(profile_id)
}

fn table_fill_bound_profile_query() -> &'static str {
    "SELECT user_profile_id FROM conversations WHERE id = $1 AND user_id = $2 LIMIT 1"
}

fn require_owned_table_fill_conversation(
    profile_id: Option<Option<Uuid>>,
) -> Result<Option<Uuid>, ApiError> {
    profile_id.ok_or_else(|| ApiError::not_found("Conversation not found"))
}

async fn load_table_fill_conversation_messages(
    pool: &PgPool,
    user_id: Uuid,
    conversation_id: Option<Uuid>,
    context_depth: i32,
) -> Result<Vec<TableFillConversationMessage>, ApiError> {
    let Some(conversation_id) = conversation_id else {
        return Ok(Vec::new());
    };
    let query = table_fill_conversation_messages_query();
    let rows = sqlx::query(&query)
        .bind(conversation_id)
        .bind(user_id)
        .bind(i64::from(context_depth) * 2)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation messages"))?;

    Ok(rows
        .into_iter()
        .rev()
        .map(|row| TableFillConversationMessage {
            role: row.get("role"),
            content: row.get("content"),
        })
        .collect())
}

fn user_context_from_profile_row(row: sqlx::postgres::PgRow) -> TableFillUserContext {
    TableFillUserContext {
        username: row.get("username"),
        persona: row.get::<Option<String>, _>("persona").unwrap_or_default(),
        signature: row
            .get::<Option<String>, _>("signature")
            .unwrap_or_default(),
        birthday: row.get::<Option<String>, _>("birthday").unwrap_or_default(),
    }
}

async fn load_table_fill_user_context(
    pool: &PgPool,
    user_id: Uuid,
    user_profile_id: Option<Uuid>,
) -> Result<TableFillUserContext, ApiError> {
    if let Some(profile_id) = user_profile_id {
        if let Some(row) = sqlx::query(
            "SELECT username, persona, signature, birthday::text AS birthday \
             FROM user_profiles \
             WHERE id = $1 AND user_id = $2 \
             LIMIT 1",
        )
        .bind(profile_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load user profile"))?
        {
            return Ok(user_context_from_profile_row(row));
        }
    }

    if let Some(row) = sqlx::query(
        "SELECT username, persona, signature, birthday::text AS birthday \
         FROM user_profiles \
         WHERE user_id = $1 AND is_default = TRUE \
         LIMIT 1",
    )
    .bind(user_id)
    .fetch_optional(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load user profile"))?
    {
        return Ok(user_context_from_profile_row(row));
    }

    let username =
        sqlx::query_scalar::<_, Option<String>>("SELECT username FROM users WHERE id = $1 LIMIT 1")
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map(|value| value.flatten())
            .map_err(|_| ApiError::internal("Failed to load user"))?
            .unwrap_or_else(|| "用户".to_string());

    Ok(TableFillUserContext {
        username,
        persona: String::new(),
        signature: String::new(),
        birthday: String::new(),
    })
}

type TableFillMemoryContext = (
    BTreeMap<String, Vec<Value>>,
    BTreeMap<String, Vec<Uuid>>,
    BTreeMap<String, Vec<MemoryTableFillColumnDescriptor>>,
);

async fn load_table_fill_memory_context(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    target_tables: &[String],
    table_scheme_tables: Option<&Value>,
) -> Result<TableFillMemoryContext, ApiError> {
    let mut memory_data = BTreeMap::new();
    let mut row_id_map = BTreeMap::new();
    let mut column_maps = BTreeMap::new();

    for table_name in target_tables {
        let table = MemoryRecordTable::from_route_name(table_name)?;
        let columns = table_columns(table_scheme_tables, table_name);
        let descriptors = table_fill_column_descriptors(table_scheme_tables, table_name);

        let mut builder = QueryBuilder::new(memory_record_select_sql(table));
        push_memory_record_scope(&mut builder, table, user_id, character_id, table_name);
        builder.push(" ORDER BY created_at");
        let rows = builder
            .build()
            .fetch_all(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load memory records"))?
            .into_iter()
            .map(memory_record_row_from_pg)
            .collect::<Vec<_>>();

        row_id_map.insert(table_name.clone(), rows.iter().map(|row| row.id).collect());
        memory_data.insert(
            table_name.clone(),
            rows.iter()
                .map(|row| serialize_memory_record_for_table_fill(row, &columns))
                .collect(),
        );
        column_maps.insert(table_name.clone(), descriptors);
    }

    Ok((memory_data, row_id_map, column_maps))
}

async fn fetch_auto_fill_config(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<Option<AutoFillConfigRow>, ApiError> {
    sqlx::query(auto_fill_config_query())
        .bind(user_id)
        .bind(character_id)
        .fetch_optional(executor)
        .await
        .map(|row| row.map(auto_fill_config_row_from_pg))
        .map_err(|_| ApiError::internal("Failed to load auto-fill config"))
}

async fn fetch_memory_visibility_config(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    user_id: Uuid,
    character_id: Uuid,
    table_name: &str,
) -> Result<Option<MemoryVisibilityConfigRow>, ApiError> {
    sqlx::query(memory_visibility_config_by_table_query())
        .bind(user_id)
        .bind(character_id)
        .bind(table_name)
        .fetch_optional(executor)
        .await
        .map(|row| row.map(memory_visibility_config_row_from_pg))
        .map_err(|_| ApiError::internal("Failed to load visibility config"))
}

async fn load_latest_memory_health_events(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<BTreeMap<String, MemoryHealthEventRow>, ApiError> {
    let rows = sqlx::query(memory_health_latest_events_query())
        .bind(user_id)
        .bind(character_id)
        .fetch_all(executor)
        .await
        .map_err(|_| ApiError::internal("Failed to load memory health"))?;

    Ok(rows
        .into_iter()
        .map(memory_health_event_row_from_pg)
        .map(|event| (event.table_name.clone(), event))
        .collect())
}

async fn fetch_latest_completed_memory_rebuild_job(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<Option<MemoryHealthRebuildJobRow>, ApiError> {
    sqlx::query(memory_health_completed_rebuild_job_query())
        .bind(user_id)
        .bind(character_id.to_string())
        .fetch_optional(executor)
        .await
        .map(|row| row.map(memory_health_rebuild_job_row_from_pg))
        .map_err(|_| ApiError::internal("Failed to load memory rebuild job"))
}

fn memory_rebuild_job_clears_stale_table_fill(job: &MemoryHealthRebuildJobRow) -> bool {
    let mode = job
        .payload
        .as_ref()
        .and_then(|payload| payload.get("mode"))
        .and_then(Value::as_str);
    let table_fill_result = match mode {
        Some("table_fill") => job.result.as_ref(),
        Some("all") => job
            .result
            .as_ref()
            .and_then(|result| result.get("table_fill")),
        _ => None,
    };
    let was_cancelled = job.result.as_ref().is_some_and(|result| {
        result.get("cancelled").and_then(Value::as_bool) == Some(true)
            || result.get("status").and_then(Value::as_str) == Some("cancelled")
    }) || table_fill_result.is_some_and(|result| {
        result.get("cancelled").and_then(Value::as_bool) == Some(true)
            || result.get("status").and_then(Value::as_str) == Some("cancelled")
    });

    !was_cancelled
        && table_fill_result
            .and_then(|result| result.get("status"))
            .and_then(Value::as_str)
            == Some("ok")
}

async fn write_memory_health_clear_audit(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    user_id: Uuid,
    character_id: Uuid,
    table_name: &str,
    job: &MemoryHealthRebuildJobRow,
) -> Result<(), ApiError> {
    let mode = job
        .payload
        .as_ref()
        .and_then(|payload| payload.get("mode"))
        .and_then(Value::as_str)
        .unwrap_or_default();
    sqlx::query(memory_health_clear_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(user_id)
        .bind(character_id)
        .bind(table_name)
        .bind(character_id)
        .bind(json!({
            "status": "healthy",
            "reason": "rebuild_completed",
            "job_id": job.id.to_string(),
            "mode": mode,
        }))
        .execute(executor)
        .await
        .map(|_| ())
        .map_err(|_| ApiError::internal("Failed to audit memory health"))
}

async fn emit_rebuild_clear_events_if_needed(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    latest_events: &BTreeMap<String, MemoryHealthEventRow>,
) -> Result<bool, ApiError> {
    let stale_tables = latest_events
        .iter()
        .filter_map(|(table_name, event)| {
            (event.source == MEMORY_HEALTH_STALE_SOURCE).then_some(table_name.as_str())
        })
        .collect::<Vec<_>>();
    if stale_tables.is_empty() {
        return Ok(false);
    }

    let Some(rebuild_job) =
        fetch_latest_completed_memory_rebuild_job(pool, user_id, character_id).await?
    else {
        return Ok(false);
    };
    if !memory_rebuild_job_clears_stale_table_fill(&rebuild_job) {
        return Ok(false);
    }

    let mut cleared_any = false;
    for table_name in stale_tables {
        let stale_log = &latest_events[table_name];
        let Some(updated_at) = rebuild_job.updated_at else {
            continue;
        };
        if stale_log.created_at > updated_at {
            continue;
        }
        write_memory_health_clear_audit(pool, user_id, character_id, table_name, &rebuild_job)
            .await?;
        cleared_any = true;
    }

    Ok(cleared_any)
}

async fn ensure_default_table_scheme(pool: &PgPool, user_id: Uuid) -> Result<(), ApiError> {
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to ensure default table scheme"))?;

    let rows = sqlx::query(system_table_schemes_query())
        .bind(user_id)
        .fetch_all(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to load default table scheme"))?;

    if rows.is_empty() {
        sqlx::query(insert_default_table_scheme_query())
            .bind(Uuid::new_v4())
            .bind(user_id)
            .bind(DEFAULT_TABLE_SCHEME_NAME)
            .bind(DEFAULT_TABLE_SCHEME_DESCRIPTION)
            .bind(default_table_scheme_tables()?)
            .fetch_one(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to create default table scheme"))?;
    } else {
        for duplicate in rows.into_iter().skip(1).map(table_scheme_row_from_pg) {
            sqlx::query(demote_table_scheme_query())
                .bind(duplicate.id)
                .execute(&mut *tx)
                .await
                .map_err(|_| {
                    ApiError::internal("Failed to demote duplicate default table scheme")
                })?;
        }
    }

    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to ensure default table scheme"))?;

    Ok(())
}

fn validated_limit(limit: Option<i64>) -> Result<i64, ApiError> {
    let value = limit.unwrap_or(50);
    if (1..=200).contains(&value) {
        Ok(value)
    } else {
        Err(ApiError::bad_request("limit must be between 1 and 200"))
    }
}

fn validated_offset(offset: Option<i64>) -> Result<i64, ApiError> {
    let value = offset.unwrap_or(0);
    if value >= 0 {
        Ok(value)
    } else {
        Err(ApiError::bad_request(
            "offset must be greater than or equal to 0",
        ))
    }
}

fn normalized_source_filter(source_type: Option<&str>) -> Option<String> {
    let normalized = source_type.unwrap_or("").trim().to_ascii_lowercase();
    if normalized.is_empty() || normalized == "all" {
        None
    } else {
        Some(normalized)
    }
}

fn validated_order(order: Option<&str>) -> Result<&'static str, ApiError> {
    let normalized = order.unwrap_or("desc").trim().to_ascii_lowercase();
    match normalized.as_str() {
        "asc" => Ok("ASC"),
        "desc" => Ok("DESC"),
        _ => Err(ApiError::bad_request("order must be asc or desc")),
    }
}

async fn ensure_character_owned(
    pool: &PgPool,
    character_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let exists: Option<Uuid> =
        sqlx::query_scalar("SELECT id FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1")
            .bind(character_id)
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load character"))?;

    exists
        .map(|_| ())
        .ok_or_else(|| ApiError::not_found("Ai Character not found"))
}

fn push_vector_filters(
    builder: &mut QueryBuilder<'_, Postgres>,
    user_id: Uuid,
    character_id: Uuid,
    source_type: Option<&str>,
    keyword: Option<&str>,
) {
    builder
        .push_bind(user_id)
        .push(" AND character_id = ")
        .push_bind(character_id);

    if let Some(source_type) = source_type {
        builder
            .push(" AND source_type = ")
            .push_bind(source_type.to_string());
    }

    if let Some(keyword) = keyword {
        let normalized_keyword = keyword.trim();
        if !normalized_keyword.is_empty() {
            builder
                .push(" AND content ILIKE ")
                .push_bind(format!("%{normalized_keyword}%"));
        }
    }
}

fn push_vector_order(builder: &mut QueryBuilder<'_, Postgres>, order: &str) {
    builder
        .push(" ORDER BY created_at ")
        .push(order)
        .push(", id ")
        .push(order);
}

async fn fetch_memory_record(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    table: MemoryRecordTable,
    record_id: Uuid,
    user_id: Uuid,
) -> Result<Option<MemoryRecordRow>, ApiError> {
    let mut builder = QueryBuilder::new(memory_record_select_sql(table));
    builder
        .push(" WHERE id = ")
        .push_bind(record_id)
        .push(" AND user_id = ")
        .push_bind(user_id)
        .push(" LIMIT 1");
    builder
        .build()
        .fetch_optional(executor)
        .await
        .map(|row| row.map(memory_record_row_from_pg))
        .map_err(|_| ApiError::internal("Failed to load memory record"))
}

async fn fetch_memory_record_response(
    pool: &PgPool,
    table: MemoryRecordTable,
    record_id: Uuid,
    user_id: Uuid,
) -> Result<MemoryRecordResponse, ApiError> {
    fetch_memory_record(pool, table, record_id, user_id)
        .await?
        .map(response_from_memory_record_row)
        .ok_or_else(|| ApiError::not_found("Record not found"))
}

fn push_memory_record_scope(
    builder: &mut QueryBuilder<'_, Postgres>,
    table: MemoryRecordTable,
    user_id: Uuid,
    character_id: Uuid,
    table_name: &str,
) {
    builder
        .push(" WHERE user_id = ")
        .push_bind(user_id)
        .push(" AND character_id = ")
        .push_bind(character_id);
    if table.is_generic() {
        builder
            .push(" AND table_name = ")
            .push_bind(table_name.to_string());
    }
}

async fn insert_memory_record(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    table: MemoryRecordTable,
    table_name: &str,
    user_id: Uuid,
    character_id: Uuid,
    content: Value,
    patch: &MemoryRecordTypedPatch,
) -> Result<Uuid, ApiError> {
    let record_id = Uuid::new_v4();
    let result = match table.kind {
        MemoryRecordTableKind::WorldAnchor => {
            let recent_life_track = match &patch.recent_life_track {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            sqlx::query(memory_record_insert_sql(table))
                .bind(record_id)
                .bind(user_id)
                .bind(character_id)
                .bind(content)
                .bind(recent_life_track)
                .execute(executor)
                .await
        }
        MemoryRecordTableKind::MentalState => {
            sqlx::query(memory_record_insert_sql(table))
                .bind(record_id)
                .bind(user_id)
                .bind(character_id)
                .bind(content)
                .execute(executor)
                .await
        }
        MemoryRecordTableKind::Characters => {
            let name = match &patch.name {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            let relationship = match &patch.relationship {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            let description = match &patch.description {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            let recent_dynamics = match &patch.recent_dynamics {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            sqlx::query(memory_record_insert_sql(table))
                .bind(record_id)
                .bind(user_id)
                .bind(character_id)
                .bind(content)
                .bind(name)
                .bind(relationship)
                .bind(description)
                .bind(recent_dynamics)
                .execute(executor)
                .await
        }
        MemoryRecordTableKind::Tasks => {
            let title = match &patch.title {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            let status = match &patch.status {
                FieldPatch::Present(value) => {
                    value.clone().unwrap_or_else(|| "pending".to_string())
                }
                FieldPatch::Absent => "pending".to_string(),
            };
            sqlx::query(memory_record_insert_sql(table))
                .bind(record_id)
                .bind(user_id)
                .bind(character_id)
                .bind(content)
                .bind(title)
                .bind(status)
                .execute(executor)
                .await
        }
        MemoryRecordTableKind::ChatSummaries => {
            let summary = match &patch.summary {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            let source_date = match &patch.source_date {
                FieldPatch::Present(value) => *value,
                FieldPatch::Absent => None,
            };
            let conversation_id = match &patch.conversation_id {
                FieldPatch::Present(value) => *value,
                FieldPatch::Absent => None,
            };
            let turn_start = match &patch.turn_start {
                FieldPatch::Present(value) => *value,
                FieldPatch::Absent => None,
            };
            let turn_end = match &patch.turn_end {
                FieldPatch::Present(value) => *value,
                FieldPatch::Absent => None,
            };
            sqlx::query(memory_record_insert_sql(table))
                .bind(record_id)
                .bind(user_id)
                .bind(character_id)
                .bind(content)
                .bind(summary)
                .bind(source_date)
                .bind(conversation_id)
                .bind(turn_start)
                .bind(turn_end)
                .execute(executor)
                .await
        }
        MemoryRecordTableKind::Events => {
            let title = match &patch.title {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            let event_date = match &patch.event_date {
                FieldPatch::Present(value) => *value,
                FieldPatch::Absent => None,
            };
            let description = match &patch.description {
                FieldPatch::Present(value) => value.clone(),
                FieldPatch::Absent => None,
            };
            sqlx::query(memory_record_insert_sql(table))
                .bind(record_id)
                .bind(user_id)
                .bind(character_id)
                .bind(content)
                .bind(title)
                .bind(event_date)
                .bind(description)
                .execute(executor)
                .await
        }
        MemoryRecordTableKind::Generic => {
            sqlx::query(memory_record_insert_sql(table))
                .bind(record_id)
                .bind(user_id)
                .bind(character_id)
                .bind(table_name)
                .bind(content)
                .execute(executor)
                .await
        }
    }
    .map_err(|_| ApiError::internal("Failed to create memory record"))?;
    if table.kind == MemoryRecordTableKind::ChatSummaries && result.rows_affected() != 1 {
        return Err(chat_summary_conversation_not_found());
    }
    Ok(record_id)
}

fn chat_summary_conversation_not_found() -> ApiError {
    ApiError::not_found("Conversation not found")
}

fn push_chat_summary_rebind_lock_ctes(
    builder: &mut QueryBuilder<'_, Postgres>,
    table: MemoryRecordTable,
    patch: &MemoryRecordTypedPatch,
    record_id: Uuid,
    user_id: Uuid,
) -> bool {
    if table.kind != MemoryRecordTableKind::ChatSummaries {
        return false;
    }
    let FieldPatch::Present(Some(conversation_id)) = &patch.conversation_id else {
        return false;
    };
    builder
        .push(
            "WITH candidate_scope AS MATERIALIZED ( \
               SELECT candidate_summary.id, candidate_summary.character_id, \
                 candidate_summary.conversation_id AS current_conversation_id, \
                 candidate_summary.message_id_start, candidate_summary.message_id_end \
               FROM memory_chat_summaries AS candidate_summary \
               WHERE candidate_summary.id = ",
        )
        .push_bind(record_id)
        .push(" AND candidate_summary.user_id = ")
        .push_bind(user_id)
        .push(
            " \
             ), conversation_lock_scope AS MATERIALIZED ( \
               SELECT scoped_conversation.id, scoped_conversation.user_id, \
                 scoped_conversation.character_id \
               FROM conversations AS scoped_conversation \
               JOIN candidate_scope \
                 ON scoped_conversation.id = candidate_scope.current_conversation_id \
                 OR (scoped_conversation.id = ",
        )
        .push_bind(*conversation_id)
        .push(" AND scoped_conversation.user_id = ")
        .push_bind(user_id)
        .push(
            " AND scoped_conversation.character_id = candidate_scope.character_id) \
               ORDER BY scoped_conversation.id \
               FOR UPDATE OF scoped_conversation \
             ), next_conversation_scope AS MATERIALIZED ( \
               SELECT conversation_lock_scope.id \
               FROM conversation_lock_scope \
               JOIN candidate_scope \
                 ON conversation_lock_scope.character_id = candidate_scope.character_id \
               WHERE conversation_lock_scope.id = ",
        )
        .push_bind(*conversation_id)
        .push(" AND conversation_lock_scope.user_id = ")
        .push_bind(user_id)
        .push(
            " \
             ), target_scope AS MATERIALIZED ( \
               SELECT locked_summary.id, locked_summary.message_id_start, \
                 locked_summary.message_id_end \
               FROM memory_chat_summaries AS locked_summary \
               JOIN candidate_scope ON candidate_scope.id = locked_summary.id \
               WHERE locked_summary.conversation_id \
                       IS NOT DISTINCT FROM candidate_scope.current_conversation_id \
                 AND locked_summary.message_id_start \
                       IS NOT DISTINCT FROM candidate_scope.message_id_start \
                 AND locked_summary.message_id_end \
                       IS NOT DISTINCT FROM candidate_scope.message_id_end \
                 AND ( \
                   candidate_scope.current_conversation_id IS NULL \
                   OR EXISTS ( \
                     SELECT 1 FROM conversation_lock_scope \
                     WHERE id = candidate_scope.current_conversation_id \
                   ) \
                 ) \
                 AND EXISTS (SELECT 1 FROM next_conversation_scope) \
               FOR UPDATE OF locked_summary \
             ), message_scope AS MATERIALIZED ( \
               SELECT scoped_message.id \
               FROM chat_messages AS scoped_message \
               JOIN next_conversation_scope \
                 ON next_conversation_scope.id = scoped_message.conversation_id \
               JOIN target_scope \
                 ON scoped_message.id = target_scope.message_id_start \
                 OR scoped_message.id = target_scope.message_id_end \
               WHERE scoped_message.deleted_at IS NULL \
               ORDER BY scoped_message.id \
               FOR UPDATE OF scoped_message \
             ) ",
        );
    true
}

fn push_chat_summary_rebind_scope(builder: &mut QueryBuilder<'_, Postgres>, enabled: bool) {
    if !enabled {
        return;
    }
    builder.push(
        " AND (target_scope.message_id_start IS NULL OR EXISTS ( \
           SELECT 1 FROM message_scope WHERE id = target_scope.message_id_start \
         )) \
         AND (target_scope.message_id_end IS NULL OR EXISTS ( \
           SELECT 1 FROM message_scope WHERE id = target_scope.message_id_end \
         ))",
    );
}

async fn update_memory_record_row(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    table: MemoryRecordTable,
    record_id: Uuid,
    user_id: Uuid,
    content: Value,
    patch: &MemoryRecordTypedPatch,
    expected_version: Option<i32>,
) -> Result<u64, ApiError> {
    let mut builder = QueryBuilder::new("");
    let chat_summary_rebind =
        push_chat_summary_rebind_lock_ctes(&mut builder, table, patch, record_id, user_id);
    builder
        .push("UPDATE ")
        .push(table.sql_table())
        .push(" SET ");
    let mut separated = builder.separated(", ");
    separated.push("content = ").push_bind_unseparated(content);
    match expected_version {
        Some(version) => {
            separated
                .push("version = ")
                .push_bind_unseparated(version + 1);
        }
        None => {
            separated.push("version = version + 1");
        }
    }
    if table.kind != MemoryRecordTableKind::ChatSummaries {
        separated.push("updated_at = NOW()");
    }
    push_allowed_update_fields(&mut separated, table, patch);
    if table.is_vectorized() {
        separated.push("embedding = NULL");
    }
    if chat_summary_rebind {
        builder.push(" FROM target_scope");
    }
    builder
        .push(" WHERE ")
        .push(table.sql_table())
        .push(".id = ")
        .push_bind(record_id)
        .push(" AND ")
        .push(table.sql_table())
        .push(".user_id = ")
        .push_bind(user_id);
    if let Some(version) = expected_version {
        builder
            .push(" AND ")
            .push(table.sql_table())
            .push(".version = ")
            .push_bind(version);
    }
    if chat_summary_rebind {
        builder.push(" AND target_scope.id = memory_chat_summaries.id");
    }
    push_chat_summary_rebind_scope(&mut builder, chat_summary_rebind);
    builder
        .build()
        .execute(executor)
        .await
        .map(|result| result.rows_affected())
        .map_err(|_| ApiError::internal("Failed to update memory record"))
}

async fn write_memory_record_audit(
    executor: impl sqlx::Executor<'_, Database = Postgres>,
    user_id: Uuid,
    character_id: Uuid,
    table_name: &str,
    record_id: Uuid,
    source: &str,
    change_patch: Value,
) -> Result<(), ApiError> {
    sqlx::query(memory_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(user_id)
        .bind(character_id)
        .bind(table_name)
        .bind(record_id)
        .bind(source)
        .bind(change_patch)
        .execute(executor)
        .await
        .map(|_| ())
        .map_err(|_| ApiError::internal("Failed to audit memory record mutation"))
}

pub async fn get_memory_health(
    Path(path): Path<MemorySupportCharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MemoryHealthResponse>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.character_id, user.id).await?;
    let mut latest_events =
        load_latest_memory_health_events(pool, user.id, path.character_id).await?;
    if emit_rebuild_clear_events_if_needed(pool, user.id, path.character_id, &latest_events).await?
    {
        latest_events = load_latest_memory_health_events(pool, user.id, path.character_id).await?;
    }

    Ok(Json(response_from_memory_health_events(
        path.character_id,
        &latest_events,
    )))
}

pub async fn get_rebuild_estimate(
    Path(path): Path<MemoryRebuildCharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MemoryRebuildEstimateContract>, ApiError> {
    let lookup = memory_rebuild_lookup_service(&state)?;
    lookup
        .ensure_character_owned(user.id, path.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let estimate = lookup
        .load_memory_rebuild_estimate(&MemoryRebuildEstimateLookupRequest {
            user_id: user.id,
            character_id: path.character_id,
        })
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    Ok(Json(estimate))
}

pub async fn start_rebuild(
    Path(path): Path<MemoryRebuildCharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MemoryRebuildStartRequest>,
) -> Result<(StatusCode, Json<CandidateMemoryRebuildRuntimeStartResponse>), ApiError> {
    let lookup = memory_rebuild_lookup_service(&state)?;
    lookup
        .ensure_character_owned(user.id, path.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;

    let service = candidate_write_service(&state)?;
    let response = service
        .start_memory_rebuild_runtime(&CandidateMemoryRebuildRuntimeStartRequest {
            user_id: user.id,
            character_id: path.character_id,
            mode: body.mode,
            start_from: body.start_from,
        })
        .await
        .map_err(map_memory_rebuild_start_error)?;
    Ok((StatusCode::CREATED, Json(response)))
}

pub async fn get_active_rebuild_job(
    Path(path): Path<MemoryRebuildCharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Option<MemoryRebuildControlPlaneResponseContract>>, ApiError> {
    let lookup = memory_rebuild_lookup_service(&state)?;
    lookup
        .ensure_character_owned(user.id, path.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let job = lookup
        .load_active_memory_rebuild_job(&MemoryRebuildActiveLookupRequest {
            user_id: user.id,
            character_id: path.character_id,
        })
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    Ok(Json(materialize_memory_rebuild_control_plane_response(
        job.as_ref(),
    )))
}

pub async fn get_rebuild_status(
    Path(path): Path<MemoryRebuildStatusPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MemoryRebuildControlPlaneResponseContract>, ApiError> {
    let lookup = memory_rebuild_lookup_service(&state)?;
    lookup
        .ensure_character_owned(user.id, path.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let job = lookup
        .load_memory_rebuild_job_status(&MemoryRebuildStatusLookupRequest {
            user_id: user.id,
            character_id: path.character_id,
            job_id: path.job_id,
        })
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let response = materialize_memory_rebuild_control_plane_response(Some(&job))
        .ok_or_else(|| ApiError::internal("Failed to materialize memory rebuild status"))?;
    Ok(Json(response))
}

pub async fn cancel_rebuild(
    Path(path): Path<MemoryRebuildCancelPath>,
    Query(query): Query<MemoryRebuildCancelQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<CandidateMemoryRebuildRuntimeCancelResponse>, ApiError> {
    let lookup = memory_rebuild_lookup_service(&state)?;
    lookup
        .ensure_character_owned(user.id, path.character_id)
        .await
        .map_err(map_memory_rebuild_lookup_error)?;
    let service = candidate_write_service(&state)?;
    let response = service
        .cancel_memory_rebuild_runtime(&CandidateMemoryRebuildRuntimeCancelRequest {
            user_id: user.id,
            character_id: path.character_id,
            job_id: path.job_id,
            discard: query.discard.unwrap_or(false),
        })
        .await
        .map_err(map_memory_rebuild_cancel_error)?;
    Ok(Json(response))
}

pub async fn get_writeback_status(
    Path(path): Path<WritebackStatusPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<WritebackStatusResponse>, ApiError> {
    read_writeback_status(&state, user.id, &path.message_id)
        .await
        .map(Json)
}

pub async fn get_deprecated_writeback_status(
    Path(path): Path<DeprecatedWritebackStatusPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<WritebackStatusResponse>, ApiError> {
    let _ = path.character_id;
    read_writeback_status(&state, user.id, &path.message_id)
        .await
        .map(Json)
}

pub async fn stream_writeback_progress(
    Path(path): Path<WritebackProgressPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<impl IntoResponse, ApiError> {
    if path.message_id.trim().is_empty() {
        return Err(ApiError::not_found("No writeback status found"));
    }

    let Some(client) = &state.redis_client else {
        return Err(ApiError::internal("redis not configured"));
    };

    let channel = writeback_progress_channel(user.id, &path.message_id);
    let mut pubsub = client
        .get_async_pubsub()
        .await
        .map_err(|_| ApiError::internal("redis pubsub unavailable"))?;
    pubsub
        .subscribe(&channel)
        .await
        .map_err(|_| ApiError::internal("redis pubsub subscribe failed"))?;

    let snapshot = read_writeback_progress_snapshot(client, user.id, &path.message_id).await;
    let live = if snapshot
        .as_ref()
        .is_some_and(writeback_progress_should_finish)
    {
        None
    } else {
        Some(WritebackProgressLiveState {
            stream: pubsub.into_on_message(),
            deadline: Instant::now() + WRITEBACK_PROGRESS_STREAM_TIMEOUT,
        })
    };

    let stream = futures_util::stream::unfold(
        WritebackProgressStreamState::Initial { snapshot, live },
        next_writeback_progress_stream_item,
    );

    let sse = Sse::new(stream).keep_alive(KeepAlive::new().interval(WRITEBACK_PROGRESS_KEEPALIVE));

    Ok(([("x-accel-buffering", "no")], sse))
}

async fn read_writeback_status(
    state: &AppState,
    user_id: Uuid,
    message_id: &str,
) -> Result<WritebackStatusResponse, ApiError> {
    if message_id.trim().is_empty() {
        return Err(writeback_status_not_found());
    }

    let Some(client) = &state.redis_client else {
        return Err(writeback_status_not_found());
    };

    let key = writeback_status_key(user_id, message_id);
    let raw = match client.get_multiplexed_async_connection().await {
        Ok(mut conn) => conn.get::<_, Option<String>>(&key).await.ok().flatten(),
        Err(_) => None,
    };

    let Some(raw) = raw else {
        return Err(writeback_status_not_found());
    };

    parse_writeback_status_payload(&raw).map_err(|_| writeback_status_not_found())
}

fn writeback_status_key(user_id: Uuid, message_id: &str) -> String {
    format!("memory_writeback:{user_id}:{message_id}")
}

fn writeback_progress_channel(user_id: Uuid, message_id: &str) -> String {
    format!("writeback_progress:{user_id}:{message_id}")
}

fn parse_writeback_status_payload(raw: &str) -> Result<WritebackStatusResponse, serde_json::Error> {
    let response: WritebackStatusResponse = serde_json::from_str(raw)?;
    if !response.detail.is_object() {
        return Err(serde_json::Error::io(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "writeback status detail must be an object",
        )));
    }
    Ok(response)
}

fn writeback_status_not_found() -> ApiError {
    ApiError::not_found("No writeback status found")
}

async fn read_writeback_progress_snapshot(
    client: &redis::Client,
    user_id: Uuid,
    message_id: &str,
) -> Option<WritebackStatusResponse> {
    let key = writeback_status_key(user_id, message_id);
    let raw = match client.get_multiplexed_async_connection().await {
        Ok(mut conn) => conn.get::<_, Option<String>>(&key).await.ok().flatten(),
        Err(_) => None,
    }?;

    parse_writeback_status_payload(&raw).ok()
}

async fn next_writeback_progress_stream_item(
    state: WritebackProgressStreamState,
) -> Option<(Result<Event, Infallible>, WritebackProgressStreamState)> {
    match state {
        WritebackProgressStreamState::Initial { snapshot, live } => {
            if let Some(snapshot) = snapshot {
                let finished = writeback_progress_should_finish(&snapshot);
                let next_state = match (finished, live) {
                    (true, _) | (false, None) => {
                        return Some((
                            Ok(writeback_progress_sse_event(&snapshot)),
                            WritebackProgressStreamState::Initial {
                                snapshot: None,
                                live: None,
                            },
                        ));
                    }
                    (false, Some(live)) => WritebackProgressStreamState::Live(live),
                };
                return Some((Ok(writeback_progress_sse_event(&snapshot)), next_state));
            }
            if let Some(live) = live {
                next_writeback_progress_live_item(live).await
            } else {
                None
            }
        }
        WritebackProgressStreamState::Live(live) => next_writeback_progress_live_item(live).await,
    }
}

async fn next_writeback_progress_live_item(
    mut live: WritebackProgressLiveState,
) -> Option<(Result<Event, Infallible>, WritebackProgressStreamState)> {
    loop {
        let remaining = live.deadline.checked_duration_since(Instant::now())?;
        let wait = remaining.min(WRITEBACK_PROGRESS_MESSAGE_TIMEOUT);
        let message = match timeout(wait, live.stream.next()).await {
            Ok(Some(message)) => message,
            Ok(None) => return None,
            Err(_) => continue,
        };
        let payload: String = match message.get_payload() {
            Ok(payload) => payload,
            Err(_) => continue,
        };
        let response = match parse_writeback_status_payload(&payload) {
            Ok(response) => response,
            Err(_) => continue,
        };
        let finished = writeback_progress_should_finish(&response);
        let next_state = if finished {
            WritebackProgressStreamState::Initial {
                snapshot: None,
                live: None,
            }
        } else {
            WritebackProgressStreamState::Live(live)
        };
        return Some((Ok(writeback_progress_sse_event(&response)), next_state));
    }
}

fn writeback_progress_should_finish(response: &WritebackStatusResponse) -> bool {
    response.step == "done"
}

fn writeback_progress_event_data(response: &WritebackStatusResponse) -> String {
    serde_json::to_string(response)
        .unwrap_or_else(|_| r#"{"step":"error","status":"error","detail":{}}"#.to_string())
}

fn writeback_progress_sse_event(response: &WritebackStatusResponse) -> Event {
    Event::default()
        .event(WRITEBACK_PROGRESS_EVENT_NAME)
        .data(writeback_progress_event_data(response))
}

pub async fn get_audit_log(
    Path(path): Path<MemorySupportCharacterPath>,
    Query(query): Query<MemoryAuditLogQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<AuditLogResponse>>, ApiError> {
    if let Some(table_name) = query.table_name.as_deref() {
        validate_memory_record_table_name(table_name)?;
    }
    let limit = validated_limit(query.limit)?;
    let offset = validated_offset(query.offset)?;
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.character_id, user.id).await?;

    let mut builder = QueryBuilder::new(memory_audit_log_list_base_query());
    builder
        .push_bind(user.id)
        .push(" AND character_id = ")
        .push_bind(path.character_id);
    if let Some(table_name) = query.table_name.as_deref() {
        builder.push(" AND table_name = ").push_bind(table_name);
    }
    push_memory_audit_log_pagination(&mut builder, limit, offset);

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list audit logs"))?;

    Ok(Json(
        rows.into_iter()
            .map(memory_audit_log_row_from_pg)
            .map(response_from_memory_audit_log_row)
            .collect(),
    ))
}

pub async fn get_visibility_config(
    Path(path): Path<MemoryVisibilityConfigPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<VisibilityConfigResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.character_id, user.id).await?;
    let rows = sqlx::query(memory_visibility_config_list_query())
        .bind(user.id)
        .bind(path.character_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list visibility config"))?;

    Ok(Json(
        rows.into_iter()
            .map(memory_visibility_config_row_from_pg)
            .map(response_from_memory_visibility_config_row)
            .collect(),
    ))
}

pub async fn update_visibility_config(
    Path(path): Path<MemoryVisibilityConfigTablePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<VisibilityConfigUpdateRequest>,
) -> Result<Json<VisibilityConfigResponse>, ApiError> {
    validate_memory_record_table_name(&path.table_name)?;
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.character_id, user.id).await?;
    let existing =
        fetch_memory_visibility_config(pool, user.id, path.character_id, &path.table_name).await?;

    let row = match (existing, body.visible) {
        (Some(existing), Some(visible)) => sqlx::query(memory_visibility_config_update_query())
            .bind(visible)
            .bind(existing.id)
            .fetch_one(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to update visibility config"))?,
        (Some(existing), None) => {
            return Ok(Json(response_from_memory_visibility_config_row(existing)));
        }
        (None, visible) => sqlx::query(memory_visibility_config_insert_query())
            .bind(Uuid::new_v4())
            .bind(user.id)
            .bind(path.character_id)
            .bind(path.table_name)
            .bind(visible.unwrap_or(true))
            .fetch_one(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to update visibility config"))?,
    };

    Ok(Json(response_from_memory_visibility_config_row(
        memory_visibility_config_row_from_pg(row),
    )))
}

pub async fn search_memory_records(
    Path(path): Path<MemoryRecordCharacterPath>,
    Query(query): Query<MemoryRecordSearchQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<MemoryRecordResponse>>, ApiError> {
    let table = MemoryRecordTable::from_route_name(&path.table_name)?;
    let keyword = query.q.unwrap_or_default().trim().to_string();
    if keyword.is_empty() {
        return Ok(Json(Vec::new()));
    }
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.character_id, user.id).await?;

    if table.search_fields().is_empty() && !table.is_generic() {
        return Ok(Json(Vec::new()));
    }

    let mut builder = QueryBuilder::new(memory_record_select_sql(table));
    push_memory_record_scope(
        &mut builder,
        table,
        user.id,
        path.character_id,
        &path.table_name,
    );
    if table.is_generic() {
        builder
            .push(" AND CAST(content AS TEXT) ILIKE ")
            .push_bind(format!("%{keyword}%"));
    } else {
        builder.push(" AND (");
        let mut separated = builder.separated(" OR ");
        for field in table.search_fields() {
            separated
                .push(*field)
                .push_unseparated(" ILIKE ")
                .push_bind_unseparated(format!("%{keyword}%"));
        }
        builder.push(")");
    }
    builder.push(" ORDER BY created_at");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to search memory records"))?;

    Ok(Json(
        rows.into_iter()
            .map(memory_record_row_from_pg)
            .map(response_from_memory_record_row)
            .collect(),
    ))
}

pub async fn list_memory_records(
    Path(path): Path<MemoryRecordPath>,
    Query(query): Query<MemoryRecordListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MemoryPaginatedResponse>, ApiError> {
    let table = MemoryRecordTable::from_route_name(&path.table_name)?;
    let limit = validated_record_limit(query.limit)?;
    let offset = validated_record_offset(query.offset)?;
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.id, user.id).await?;

    let mut count_builder = QueryBuilder::new("SELECT COUNT(*)::BIGINT FROM ");
    count_builder.push(table.sql_table());
    push_memory_record_scope(
        &mut count_builder,
        table,
        user.id,
        path.id,
        &path.table_name,
    );
    let total = count_builder
        .build_query_scalar::<i64>()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count memory records"))?;

    let mut page_builder = QueryBuilder::new(memory_record_select_sql(table));
    push_memory_record_scope(&mut page_builder, table, user.id, path.id, &path.table_name);
    page_builder
        .push(" ORDER BY created_at LIMIT ")
        .push_bind(limit)
        .push(" OFFSET ")
        .push_bind(offset);
    let rows = page_builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list memory records"))?;

    Ok(Json(MemoryPaginatedResponse {
        items: rows
            .into_iter()
            .map(memory_record_row_from_pg)
            .map(response_from_memory_record_row)
            .collect(),
        total,
        limit,
        offset,
    }))
}

pub async fn create_memory_record(
    Path(path): Path<MemoryRecordPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<(StatusCode, Json<MemoryRecordResponse>), ApiError> {
    let table = MemoryRecordTable::from_route_name(&path.table_name)?;
    let map = request_object(body)?;
    let content = parse_content(&map)?;
    let patch = parse_memory_record_typed_patch(&map)?;
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.id, user.id).await?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create memory record"))?;

    let existing = if table.is_single_row() {
        let mut existing_builder = QueryBuilder::new(memory_record_select_sql(table));
        push_memory_record_scope(
            &mut existing_builder,
            table,
            user.id,
            path.id,
            &path.table_name,
        );
        existing_builder.push(" LIMIT 1 FOR UPDATE");
        existing_builder
            .build()
            .fetch_optional(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to load memory record"))?
            .map(memory_record_row_from_pg)
    } else {
        None
    };

    let (record_id, audit_source, audit_patch) = if let Some(existing) = existing {
        update_memory_record_row(
            &mut *tx,
            table,
            existing.id,
            user.id,
            content.clone(),
            &patch,
            None,
        )
        .await?;
        (
            existing.id,
            "user_manual",
            json!({ "old": existing.content, "new": content }),
        )
    } else {
        let record_id = insert_memory_record(
            &mut *tx,
            table,
            &path.table_name,
            user.id,
            path.id,
            content.clone(),
            &patch,
        )
        .await?;
        (record_id, "user_manual_create", json!({ "new": content }))
    };
    write_memory_record_audit(
        &mut *tx,
        user.id,
        path.id,
        &path.table_name,
        record_id,
        audit_source,
        audit_patch,
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create memory record"))?;
    Ok((
        StatusCode::CREATED,
        Json(fetch_memory_record_response(pool, table, record_id, user.id).await?),
    ))
}

pub async fn update_memory_record(
    Path(path): Path<MemoryRecordPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<MemoryRecordResponse>, ApiError> {
    let table = MemoryRecordTable::from_route_name(&path.table_name)?;
    let map = request_object(body)?;
    let content = parse_content(&map)?;
    let patch = parse_memory_record_typed_patch(&map)?;
    let pool = db_pool(&state)?;
    let existing = fetch_memory_record(pool, table, path.id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Record not found"))?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update memory record"))?;
    let changed = update_memory_record_row(
        &mut *tx,
        table,
        path.id,
        user.id,
        content.clone(),
        &patch,
        None,
    )
    .await?;
    if changed == 0 {
        return Err(
            if table.kind == MemoryRecordTableKind::ChatSummaries
                && matches!(&patch.conversation_id, FieldPatch::Present(Some(_)))
            {
                chat_summary_conversation_not_found()
            } else {
                ApiError::not_found("Record not found")
            },
        );
    }
    write_memory_record_audit(
        &mut *tx,
        user.id,
        existing.character_id,
        &path.table_name,
        path.id,
        "user_manual",
        json!({ "old": existing.content, "new": content }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update memory record"))?;

    Ok(Json(
        fetch_memory_record_response(pool, table, path.id, user.id).await?,
    ))
}

pub async fn ai_update_memory_record(
    Path(path): Path<MemoryRecordPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<MemoryRecordResponse>, ApiError> {
    let table = MemoryRecordTable::from_route_name(&path.table_name)?;
    let map = request_object(body)?;
    let content = parse_content(&map)?;
    let expected_version = parse_expected_version(&map)?;
    let pool = db_pool(&state)?;
    let Some(existing) = fetch_memory_record(pool, table, path.id, user.id).await? else {
        return Err(ApiError::conflict(
            "Version conflict: record was modified by user",
        ));
    };

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to update memory record"))?;
    let changed = update_memory_record_row(
        &mut *tx,
        table,
        path.id,
        user.id,
        content.clone(),
        &MemoryRecordTypedPatch::default(),
        Some(expected_version),
    )
    .await?;
    if changed == 0 {
        write_memory_record_audit(
            &mut *tx,
            user.id,
            existing.character_id,
            &path.table_name,
            path.id,
            "ai_auto_discarded",
            json!({ "attempted": content, "expected_version": expected_version }),
        )
        .await?;
        tx.commit()
            .await
            .map_err(|_| ApiError::internal("Failed to audit memory record mutation"))?;
        return Err(ApiError::conflict(
            "Version conflict: record was modified by user",
        ));
    }

    write_memory_record_audit(
        &mut *tx,
        user.id,
        existing.character_id,
        &path.table_name,
        path.id,
        "ai_auto",
        json!({ "new": content, "version": expected_version + 1 }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to update memory record"))?;

    Ok(Json(
        fetch_memory_record_response(pool, table, path.id, user.id).await?,
    ))
}

pub async fn delete_memory_record(
    Path(path): Path<MemoryRecordPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let table = MemoryRecordTable::from_route_name(&path.table_name)?;
    let pool = db_pool(&state)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to delete memory record"))?;
    let deleted = sqlx::query(
        format!(
            "DELETE FROM {} WHERE id = $1 AND user_id = $2 RETURNING character_id, content",
            table.sql_table()
        )
        .as_str(),
    )
    .bind(path.id)
    .bind(user.id)
    .fetch_optional(&mut *tx)
    .await
    .map_err(|_| ApiError::internal("Failed to delete memory record"))?;
    let Some(deleted) = deleted else {
        return Err(ApiError::not_found("Record not found"));
    };
    let character_id: Uuid = deleted.get("character_id");
    let old_content: Value = deleted.get("content");
    write_memory_record_audit(
        &mut *tx,
        user.id,
        character_id,
        &path.table_name,
        path.id,
        "user_manual_delete",
        json!({ "old": old_content }),
    )
    .await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to delete memory record"))?;
    Ok(StatusCode::NO_CONTENT)
}

pub async fn list_vectors(
    Path(character_id): Path<Uuid>,
    Query(query): Query<VectorListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<VectorRecordResponse>>, ApiError> {
    let limit = validated_limit(query.limit)?;
    let offset = validated_offset(query.offset)?;
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, character_id, user.id).await?;

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(list_vectors_base_query());
    push_vector_filters(&mut builder, user.id, character_id, None, None);
    push_vector_order(&mut builder, "DESC");
    builder
        .push(" LIMIT ")
        .push_bind(limit)
        .push(" OFFSET ")
        .push_bind(offset);

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list memory vectors"))?;

    Ok(Json(
        rows.into_iter()
            .map(vector_row_from_pg)
            .map(response_from_vector_row)
            .collect(),
    ))
}

pub async fn list_vectors_page(
    Path(character_id): Path<Uuid>,
    Query(query): Query<VectorPageQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<VectorPaginatedResponse>, ApiError> {
    let limit = validated_limit(query.limit)?;
    let offset = validated_offset(query.offset)?;
    let source_type = normalized_source_filter(query.source_type.as_deref());
    let keyword = query.q.as_deref();
    let order = validated_order(query.order.as_deref())?;
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, character_id, user.id).await?;

    let mut count_builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(vector_page_count_base_query());
    push_vector_filters(
        &mut count_builder,
        user.id,
        character_id,
        source_type.as_deref(),
        keyword,
    );
    let total = count_builder
        .build_query_scalar::<i64>()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to count memory vectors"))?;

    let mut page_builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(vector_page_base_query());
    push_vector_filters(
        &mut page_builder,
        user.id,
        character_id,
        source_type.as_deref(),
        keyword,
    );
    push_vector_order(&mut page_builder, order);
    page_builder
        .push(" LIMIT ")
        .push_bind(limit)
        .push(" OFFSET ")
        .push_bind(offset);

    let rows = page_builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list memory vectors"))?;

    Ok(Json(VectorPaginatedResponse {
        items: rows
            .into_iter()
            .map(vector_row_from_pg)
            .map(response_from_vector_row)
            .collect(),
        total,
        limit,
        offset,
    }))
}

pub async fn get_vector_detail(
    Path(path): Path<VectorDetailPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<VectorRecordResponse>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.character_id, user.id).await?;

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(vector_detail_base_query());
    builder
        .push_bind(user.id)
        .push(" AND character_id = ")
        .push_bind(path.character_id)
        .push(" AND id = ")
        .push_bind(path.vector_id)
        .push(" LIMIT 1");

    let row = builder
        .build()
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load memory vector"))?
        .ok_or_else(|| ApiError::not_found("Memory vector not found"))?;

    Ok(Json(response_from_vector_row(vector_row_from_pg(row))))
}

pub async fn clear_vectors(
    Path(character_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to clear memory vectors"))?;

    let character_exists: Option<Uuid> =
        sqlx::query_scalar("SELECT id FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1")
            .bind(character_id)
            .bind(user.id)
            .fetch_optional(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to load character"))?;
    if character_exists.is_none() {
        return Err(ApiError::not_found("Ai Character not found"));
    }

    let deleted_count = sqlx::query(vector_clear_delete_query())
        .bind(user.id)
        .bind(character_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to clear memory vectors"))?
        .rows_affected();

    for query in vector_clear_structured_embedding_queries() {
        sqlx::query(query)
            .bind(user.id)
            .bind(character_id)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to clear structured memory embeddings"))?;
    }

    sqlx::query(vector_clear_embedding_lock_reset_query())
        .bind(character_id)
        .bind(user.id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to reset memory embedding lock"))?;

    sqlx::query(vector_clear_audit_insert_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(character_id)
        .bind(character_id)
        .bind(json!({ "deleted_count": deleted_count }))
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to audit memory vector clear"))?;

    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to clear memory vectors"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn list_table_schemes(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<TableSchemeResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_default_table_scheme(pool, user.id).await?;
    let rows = sqlx::query(table_schemes_query())
        .bind(user.id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list table schemes"))?;

    Ok(Json(
        rows.into_iter()
            .map(table_scheme_row_from_pg)
            .map(response_from_table_scheme_row)
            .collect(),
    ))
}

pub async fn create_table_scheme(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableSchemeCreateRequest>,
) -> Result<(StatusCode, Json<TableSchemeResponse>), ApiError> {
    validate_table_scheme_name(&body.name)?;
    let tables = body.tables.unwrap_or_else(|| json!({}));
    validate_table_scheme_tables(&tables)?;

    let pool = db_pool(&state)?;
    let row = sqlx::query(insert_table_scheme_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(body.name)
        .bind(body.description)
        .bind(tables)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to create table scheme"))?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_table_scheme_row(table_scheme_row_from_pg(
            row,
        ))),
    ))
}

pub async fn update_table_scheme(
    Path(path): Path<TableSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableSchemeUpdateRequest>,
) -> Result<Json<TableSchemeResponse>, ApiError> {
    if let Some(name) = body.name.as_deref() {
        validate_table_scheme_name(name)?;
    }
    if let Some(tables) = body.tables.as_ref() {
        validate_table_scheme_tables(tables)?;
    }

    let pool = db_pool(&state)?;
    let existing = fetch_table_scheme(pool, path.scheme_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Table scheme not found"))?;
    if existing.is_system {
        return Err(ApiError::forbidden("Cannot edit system table scheme"));
    }

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new("UPDATE table_schemes SET ");
    let mut separated = builder.separated(", ");
    if let Some(name) = body.name {
        separated.push("name = ").push_bind_unseparated(name);
    }
    if let Some(description) = body.description {
        separated
            .push("description = ")
            .push_bind_unseparated(description);
    }
    if let Some(tables) = body.tables {
        separated.push("tables = ").push_bind_unseparated(tables);
    }
    separated.push("updated_at = NOW()");
    builder
        .push(" WHERE id = ")
        .push_bind(path.scheme_id)
        .push(" AND user_id = ")
        .push_bind(user.id)
        .push(
            " RETURNING id, created_at, updated_at, user_id, name, description, is_system, tables",
        );

    let row = builder
        .build()
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update table scheme"))?;

    Ok(Json(response_from_table_scheme_row(
        table_scheme_row_from_pg(row),
    )))
}

pub async fn delete_table_scheme(
    Path(path): Path<TableSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let existing = fetch_table_scheme(pool, path.scheme_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Table scheme not found"))?;
    if existing.is_system {
        return Err(ApiError::forbidden("Cannot delete system table scheme"));
    }

    sqlx::query(delete_table_scheme_query())
        .bind(path.scheme_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete table scheme"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn duplicate_table_scheme(
    Path(path): Path<TableSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<(StatusCode, Json<TableSchemeResponse>), ApiError> {
    let pool = db_pool(&state)?;
    let source = fetch_table_scheme(pool, path.scheme_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Table scheme not found"))?;

    let row = sqlx::query(insert_table_scheme_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(format!("{} (副本)", source.name))
        .bind(source.description)
        .bind(source.tables)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to duplicate table scheme"))?;

    Ok((
        StatusCode::CREATED,
        Json(response_from_table_scheme_row(table_scheme_row_from_pg(
            row,
        ))),
    ))
}

pub async fn list_table_fill_schemes(
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<TableFillSchemeResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let rows = sqlx::query(table_fill_schemes_query())
        .bind(user.id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list table fill schemes"))?;

    let schemes = rows
        .into_iter()
        .map(table_fill_scheme_row_from_pg)
        .map(response_from_table_fill_scheme_row)
        .collect::<Result<Vec<_>, _>>()?;

    Ok(Json(schemes))
}

pub async fn create_table_fill_scheme(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableFillSchemeCreateRequest>,
) -> Result<(StatusCode, Json<TableFillSchemeResponse>), ApiError> {
    validate_table_fill_scheme_name(&body.name)?;
    validate_table_fill_scheme_temperature(body.temperature)?;
    let custom_blocks = body.blocks.unwrap_or_default();
    for block in &custom_blocks {
        validate_table_fill_block_create(block)?;
    }

    let pool = db_pool(&state)?;
    let scheme_id = Uuid::new_v4();
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to create table fill scheme"))?;

    sqlx::query(insert_table_fill_scheme_query())
        .bind(scheme_id)
        .bind(user.id)
        .bind(body.name)
        .bind(&body.prompt_text)
        .bind(body.temperature)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to create table fill scheme"))?;

    if custom_blocks.is_empty() {
        sqlx::query(insert_table_fill_scheme_block_query())
            .bind(Uuid::new_v4())
            .bind(scheme_id)
            .bind("system")
            .bind("Main Prompt")
            .bind(&body.prompt_text)
            .bind(true)
            .bind(0_i32)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to create table fill scheme block"))?;
    } else {
        for block in custom_blocks {
            sqlx::query(insert_table_fill_scheme_block_query())
                .bind(Uuid::new_v4())
                .bind(scheme_id)
                .bind(block.role)
                .bind(block.title)
                .bind(block.content)
                .bind(block.enabled)
                .bind(block.order_no)
                .execute(&mut *tx)
                .await
                .map_err(|_| ApiError::internal("Failed to create table fill scheme block"))?;
        }
    }

    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to create table fill scheme"))?;

    Ok((
        StatusCode::CREATED,
        Json(fetch_table_fill_scheme_response(pool, scheme_id, user.id).await?),
    ))
}

pub async fn update_table_fill_scheme(
    Path(path): Path<TableFillSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableFillSchemeUpdateRequest>,
) -> Result<Json<TableFillSchemeResponse>, ApiError> {
    if let Some(name) = body.name.as_deref() {
        validate_table_fill_scheme_name(name)?;
    }
    if let Some(temperature) = body.temperature {
        validate_table_fill_scheme_temperature(temperature)?;
    }

    let pool = db_pool(&state)?;
    let is_default: Option<bool> = sqlx::query_scalar(table_fill_scheme_ownership_query())
        .bind(path.scheme_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load table fill scheme"))?;
    let is_default = is_default.ok_or_else(|| ApiError::not_found("Scheme not found"))?;
    if is_default && (body.name.is_some() || body.prompt_text.is_some()) {
        return Err(ApiError::forbidden(
            "Cannot modify default scheme name or prompt",
        ));
    }

    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new("UPDATE table_fill_schemes SET ");
    let mut separated = builder.separated(", ");
    if let Some(name) = body.name {
        separated.push("name = ").push_bind_unseparated(name);
    }
    if let Some(prompt_text) = body.prompt_text {
        separated
            .push("prompt_text = ")
            .push_bind_unseparated(prompt_text);
    }
    if let Some(temperature) = body.temperature {
        separated
            .push("temperature = ")
            .push_bind_unseparated(temperature);
    }
    separated.push("updated_at = NOW()");
    builder
        .push(" WHERE id = ")
        .push_bind(path.scheme_id)
        .push(" AND user_id = ")
        .push_bind(user.id);

    builder
        .build()
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update table fill scheme"))?;

    Ok(Json(
        fetch_table_fill_scheme_response(pool, path.scheme_id, user.id).await?,
    ))
}

pub async fn delete_table_fill_scheme(
    Path(path): Path<TableFillSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let is_default: Option<bool> = sqlx::query_scalar(table_fill_scheme_ownership_query())
        .bind(path.scheme_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load table fill scheme"))?;
    let is_default = is_default.ok_or_else(|| ApiError::not_found("Scheme not found"))?;
    if is_default {
        return Err(ApiError::forbidden("Cannot delete default scheme"));
    }

    sqlx::query(table_fill_scheme_delete_query())
        .bind(path.scheme_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete table fill scheme"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn duplicate_table_fill_scheme(
    Path(path): Path<TableFillSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<(StatusCode, Json<TableFillSchemeResponse>), ApiError> {
    let pool = db_pool(&state)?;
    let source = fetch_table_fill_scheme(pool, path.scheme_id, user.id)
        .await?
        .ok_or_else(|| ApiError::not_found("Scheme not found"))?;
    let blocks = serde_json::from_value::<Vec<TableFillSchemeBlockResponse>>(source.blocks)
        .map_err(|_| ApiError::internal("Failed to parse table fill scheme blocks"))?;

    let duplicate_id = Uuid::new_v4();
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to duplicate table fill scheme"))?;

    sqlx::query(insert_table_fill_scheme_query())
        .bind(duplicate_id)
        .bind(user.id)
        .bind(format!("{} (副本)", source.name))
        .bind(source.prompt_text)
        .bind(source.temperature)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to duplicate table fill scheme"))?;

    for block in blocks {
        sqlx::query(insert_table_fill_scheme_block_query())
            .bind(Uuid::new_v4())
            .bind(duplicate_id)
            .bind(block.role)
            .bind(block.title)
            .bind(block.content)
            .bind(block.enabled)
            .bind(block.order_no)
            .execute(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to duplicate table fill scheme block"))?;
    }

    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to duplicate table fill scheme"))?;

    Ok((
        StatusCode::CREATED,
        Json(fetch_table_fill_scheme_response(pool, duplicate_id, user.id).await?),
    ))
}

pub async fn create_table_fill_scheme_block(
    Path(path): Path<TableFillSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableFillSchemeBlockCreateRequest>,
) -> Result<(StatusCode, Json<TableFillSchemeBlockResponse>), ApiError> {
    validate_table_fill_block_create(&body)?;
    let pool = db_pool(&state)?;
    let is_default: Option<bool> = sqlx::query_scalar(table_fill_scheme_ownership_query())
        .bind(path.scheme_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load table fill scheme"))?;
    let is_default = is_default.ok_or_else(|| ApiError::not_found("Scheme not found"))?;
    if is_default {
        return Err(ApiError::forbidden("Cannot modify default scheme"));
    }

    let block_id = Uuid::new_v4();
    sqlx::query(insert_table_fill_scheme_block_query())
        .bind(block_id)
        .bind(path.scheme_id)
        .bind(body.role)
        .bind(body.title)
        .bind(body.content)
        .bind(body.enabled)
        .bind(body.order_no)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to create table fill scheme block"))?;

    Ok((
        StatusCode::CREATED,
        Json(fetch_table_fill_scheme_block_response(pool, block_id, user.id).await?),
    ))
}

pub async fn update_table_fill_scheme_block(
    Path(path): Path<TableFillSchemeBlockPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableFillSchemeBlockUpdateRequest>,
) -> Result<Json<TableFillSchemeBlockResponse>, ApiError> {
    validate_table_fill_block_update(&body)?;
    let pool = db_pool(&state)?;
    let row = sqlx::query(table_fill_scheme_block_ownership_query())
        .bind(path.block_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load table fill scheme block"))?
        .ok_or_else(|| ApiError::not_found("Block not found"))?;
    let is_default: bool = row.get("is_default");
    if is_default {
        return Err(ApiError::forbidden("Cannot modify default scheme"));
    }

    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new("UPDATE table_fill_scheme_blocks SET ");
    let mut separated = builder.separated(", ");
    if let Some(role) = body.role {
        separated.push("role = ").push_bind_unseparated(role);
    }
    if let Some(title) = body.title {
        separated.push("title = ").push_bind_unseparated(title);
    }
    if let Some(content) = body.content {
        separated.push("content = ").push_bind_unseparated(content);
    }
    if let Some(enabled) = body.enabled {
        separated.push("enabled = ").push_bind_unseparated(enabled);
    }
    if let Some(order_no) = body.order_no {
        separated
            .push("order_no = ")
            .push_bind_unseparated(order_no);
    }
    separated.push("updated_at = NOW()");
    builder.push(" WHERE id = ").push_bind(path.block_id);

    builder
        .build()
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update table fill scheme block"))?;

    Ok(Json(
        fetch_table_fill_scheme_block_response(pool, path.block_id, user.id).await?,
    ))
}

pub async fn delete_table_fill_scheme_block(
    Path(path): Path<TableFillSchemeBlockPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let row = sqlx::query(table_fill_scheme_block_ownership_query())
        .bind(path.block_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load table fill scheme block"))?
        .ok_or_else(|| ApiError::not_found("Block not found"))?;
    let is_default: bool = row.get("is_default");
    if is_default {
        return Err(ApiError::forbidden("Cannot modify default scheme"));
    }

    sqlx::query(table_fill_scheme_block_delete_query())
        .bind(path.block_id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete table fill scheme block"))?;

    Ok(StatusCode::NO_CONTENT)
}

pub async fn reorder_table_fill_scheme_blocks(
    Path(path): Path<TableFillSchemePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<BlockReorderRequest>,
) -> Result<Json<Value>, ApiError> {
    let pool = db_pool(&state)?;
    let is_default: Option<bool> = sqlx::query_scalar(table_fill_scheme_ownership_query())
        .bind(path.scheme_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load table fill scheme"))?;
    let is_default = is_default.ok_or_else(|| ApiError::not_found("Scheme not found"))?;
    if is_default {
        return Err(ApiError::forbidden("Cannot modify default scheme"));
    }

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to reorder table fill scheme blocks"))?;
    for (order_no, block_id) in body.block_ids.into_iter().enumerate() {
        sqlx::query(
            "UPDATE table_fill_scheme_blocks \
             SET order_no = $1, updated_at = NOW() \
             WHERE id = $2 AND scheme_id = $3",
        )
        .bind(order_no as i32)
        .bind(block_id)
        .bind(path.scheme_id)
        .execute(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to reorder table fill scheme blocks"))?;
    }
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to reorder table fill scheme blocks"))?;

    Ok(Json(json!({ "ok": true })))
}

pub async fn generate_table_fill(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableFillGenerateRequest>,
) -> Result<Json<TableFillResponse>, ApiError> {
    let context_depth = validate_table_fill_context_depth(body.context_depth)?;
    let pool = db_pool(&state)?;
    let character_name = load_character_name(pool, user.id, body.character_id).await?;
    let table_scheme_tables =
        load_table_fill_table_scheme_tables(pool, user.id, body.table_scheme_id).await?;
    let valid_names = valid_table_names_for_scheme(table_scheme_tables.as_ref());
    let target_tables = target_table_names(body.table_names, table_scheme_tables.as_ref());
    validate_table_fill_target_tables(&target_tables, &valid_names)?;

    let (memory_data, row_id_map, column_maps) = load_table_fill_memory_context(
        pool,
        user.id,
        body.character_id,
        &target_tables,
        table_scheme_tables.as_ref(),
    )
    .await?;
    let bound_profile_id =
        load_table_fill_bound_profile_id(pool, user.id, body.conversation_id).await?;
    let messages =
        load_table_fill_conversation_messages(pool, user.id, body.conversation_id, context_depth)
            .await?;
    let user_context = load_table_fill_user_context(pool, user.id, bound_profile_id).await?;
    let (blocks, prompt_text, temperature) = load_table_fill_scheme_blocks_and_temperature(
        pool,
        user.id,
        body.scheme_id,
        body.prompt_text,
    )
    .await?;

    let prompt_messages = build_fill_prompt_messages(
        &character_name,
        &messages,
        &memory_data,
        &target_tables,
        &prompt_text,
        &blocks,
        table_scheme_tables.as_ref(),
        &user_context,
    );
    let prompt = render_table_fill_text_prompt(&prompt_messages);
    let execution =
        execute_table_fill_text_runtime(&state, pool, user.id, &prompt, temperature).await?;
    let usage = token_usage_from_text_execution(user.id, body.conversation_id, &execution);
    let token_usage_result = insert_token_usage(pool, &usage).await;
    if let Err(error) = &token_usage_result {
        eprintln!(
            "table_fill_token_usage_recording_failed user_id={} conversation_id={:?} error={error}",
            user.id, body.conversation_id
        );
    }
    let parser_context =
        table_fill_parser_context(&valid_names, &target_tables, row_id_map, column_maps);
    let parsed = parse_memory_table_fill_llm_response(&execution.response.content, &parser_context);

    Ok(Json(table_fill_response(
        parsed.thought,
        parsed
            .instructions
            .into_iter()
            .map(table_fill_instruction_from_plan)
            .collect(),
        token_usage_result,
    )))
}

pub async fn apply_table_fill(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<TableFillApplyRequest>,
) -> Result<Json<TableFillApplyResult>, ApiError> {
    for instruction in &body.instructions {
        validate_table_fill_apply_instruction(instruction)?;
    }

    let pool = db_pool(&state)?;
    ensure_character_owned(pool, body.character_id, user.id).await?;
    let instructions = body
        .instructions
        .into_iter()
        .map(table_fill_instruction_to_plan)
        .collect::<Vec<_>>();
    let request = MemoryTableFillApplyRuntimeRequest {
        user_id: user.id,
        character_id: body.character_id,
        instructions: instructions.clone(),
        source_message_ids: Vec::new(),
        chat_summary_metadata: Map::new(),
    };
    let repository = SqlxMemoryTableFillMutationRepository::new(pool.clone());
    let response = apply_memory_table_fill_instructions(&repository, &request).await;

    let candidates = table_fill_embedding_candidates(&instructions, &response.results);
    let embedding_results = if candidates.is_empty() {
        Vec::new()
    } else {
        match encryption_key_from_state(&state) {
            Ok(encryption_key_b64) => {
                let embedding_repository = SqlxCandidateWriteRepository::new(pool.clone());
                let gateway = LiveMemoryTableFillEmbeddingGateway {
                    resolver: SqlxEmbeddingRuntimeResolver::new(pool.clone()),
                    client: Client::new(),
                    encryption_key_b64,
                    openai_compat_litellm_enabled: state.openai_compat_litellm_enabled,
                };
                apply_memory_table_fill_embedding_side_effects(
                    &embedding_repository,
                    &gateway,
                    &MemoryTableFillEmbeddingRuntimeRequest {
                        user_id: user.id,
                        character_id: body.character_id,
                        conversation_id: None,
                        candidates,
                    },
                )
                .await
                .results
            }
            Err(error) => table_fill_embedding_config_errors(&candidates, &error.detail),
        }
    };

    Ok(Json(table_fill_apply_result(
        response.results,
        embedding_results,
    )))
}

pub async fn get_auto_fill_config(
    Path(path): Path<AutoFillConfigPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Option<AutoFillConfigResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_character_owned(pool, path.character_id, user.id).await?;
    let response = fetch_auto_fill_config(pool, user.id, path.character_id)
        .await?
        .map(response_from_auto_fill_config_row)
        .transpose()?;
    Ok(Json(response))
}

pub async fn upsert_auto_fill_config(
    Path(path): Path<AutoFillConfigPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<AutoFillConfigUpsertRequest>,
) -> Result<Json<AutoFillConfigResponse>, ApiError> {
    validate_auto_fill_config_upsert(&body)?;
    let table_configs =
        table_configs_to_json(normalize_auto_fill_table_configs(body.table_configs));
    let pool = db_pool(&state)?;
    validate_memory_table_fill_auto_config_ownership(
        pool,
        user.id,
        path.character_id,
        body.scheme_id,
        body.table_scheme_id,
    )
    .await
    .map_err(map_auto_fill_config_ownership_error)?;

    sqlx::query(auto_fill_config_upsert_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(path.character_id)
        .bind(body.enabled)
        .bind(body.scheme_id)
        .bind(body.table_scheme_id)
        .bind(body.context_depth)
        .bind(body.update_frequency)
        .bind(table_configs)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to upsert auto-fill config"))?;

    let row = fetch_auto_fill_config(pool, user.id, path.character_id)
        .await?
        .ok_or_else(|| ApiError::internal("Failed to reload auto-fill config"))?;
    Ok(Json(response_from_auto_fill_config_row(row)?))
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use axum::{
        Json,
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::{Value, json};
    use uuid::Uuid;

    use super::{
        AutoFillConfigPath, AutoFillConfigRow, AutoFillConfigUpsertRequest, BlockReorderRequest,
        FieldPatch, MemoryAuditLogQuery, MemoryAuditLogRow, MemoryHealthEventRow,
        MemoryHealthRebuildJobRow, MemoryRecordCharacterPath, MemoryRecordListQuery,
        MemoryRecordPath, MemoryRecordRow, MemoryRecordSearchQuery, MemoryRecordTable,
        MemoryRecordTableKind, MemoryRecordTypedPatch, MemorySupportCharacterPath,
        MemoryVisibilityConfigPath, MemoryVisibilityConfigRow, MemoryVisibilityConfigTablePath,
        TableAutoFillConfig, TableFillSchemeBlockCreateRequest, TableFillSchemeBlockPath,
        TableFillSchemeBlockUpdateRequest, TableFillSchemeCreateRequest, TableFillSchemePath,
        TableFillSchemeRow, TableFillSchemeUpdateRequest, TableSchemeRow, VectorDetailPath,
        VectorListQuery, VectorPageQuery, VectorRow, VisibilityConfigUpdateRequest,
        auto_fill_config_query, auto_fill_config_upsert_query, build_vector_preview,
        chat_summary_conversation_not_found, clear_vectors, create_memory_record,
        create_table_fill_scheme, create_table_fill_scheme_block, default_auto_fill_context_depth,
        default_auto_fill_update_frequency, default_table_scheme_tables, delete_memory_record,
        delete_table_fill_scheme, delete_table_fill_scheme_block, delete_table_scheme_query,
        demote_table_scheme_query, duplicate_table_fill_scheme, get_audit_log,
        get_auto_fill_config, get_memory_health, get_vector_detail, get_visibility_config,
        insert_default_table_scheme_query, insert_table_fill_scheme_block_query,
        insert_table_fill_scheme_query, insert_table_scheme_query, list_memory_records,
        list_table_fill_schemes, list_table_schemes, list_vectors, list_vectors_base_query,
        list_vectors_page, map_auto_fill_config_ownership_error, memory_audit_insert_query,
        memory_audit_log_list_base_query, memory_health_clear_audit_insert_query,
        memory_health_completed_rebuild_job_query, memory_health_latest_events_query,
        memory_rebuild_job_clears_stale_table_fill, memory_record_insert_sql,
        memory_record_select_sql, memory_visibility_config_insert_query,
        memory_visibility_config_list_query, memory_visibility_config_update_query,
        normalize_auto_fill_table_configs, normalize_source_message_ids, normalized_source_filter,
        parse_content, parse_expected_version, parse_memory_record_typed_patch,
        parse_writeback_status_payload, push_chat_summary_rebind_lock_ctes,
        push_chat_summary_rebind_scope, push_memory_record_scope, push_vector_order,
        reorder_table_fill_scheme_blocks, request_object, require_owned_table_fill_conversation,
        response_from_auto_fill_config_row, response_from_memory_audit_log_row,
        response_from_memory_health_events, response_from_memory_record_row,
        response_from_memory_visibility_config_row, response_from_table_fill_scheme_row,
        response_from_table_scheme_row, response_from_vector_row, search_memory_records,
        system_table_schemes_query, table_configs_from_json, table_configs_to_json,
        table_fill_bound_profile_query, table_fill_scheme_block_by_id_query,
        table_fill_scheme_block_delete_query, table_fill_scheme_block_ownership_query,
        table_fill_scheme_by_id_query, table_fill_scheme_delete_query,
        table_fill_scheme_ownership_query, table_fill_schemes_query, table_scheme_by_id_query,
        table_schemes_query, update_memory_record, update_table_fill_scheme,
        update_table_fill_scheme_block, update_visibility_config, upsert_auto_fill_config,
        validate_auto_fill_config_upsert, validate_memory_record_table_name,
        validate_table_scheme_name, validate_table_scheme_tables, validated_limit,
        validated_offset, validated_order, validated_record_limit, validated_record_offset,
        vector_clear_audit_insert_query, vector_clear_delete_query,
        vector_clear_embedding_lock_reset_query, vector_clear_structured_embedding_queries,
        vector_detail_base_query, vector_page_base_query, vector_page_count_base_query,
        writeback_progress_channel, writeback_progress_event_data,
        writeback_progress_should_finish, writeback_status_key,
    };
    use crate::{
        MemoryTableFillEmbeddingCandidate, MemoryTableFillEmbeddingInstructionResult,
        MemoryTableFillInstructionResult,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;
    use sqlx::{Postgres, QueryBuilder};

    #[test]
    fn table_fill_token_usage_failure_is_explicit_and_non_fatal() {
        let (recorded, warnings) = super::table_fill_token_usage_outcome::<()>(Err(()));

        assert!(!recorded);
        assert_eq!(
            warnings,
            vec![super::TABLE_FILL_TOKEN_USAGE_LEDGER_WARNING.to_string()]
        );

        let (recorded, warnings) = super::table_fill_token_usage_outcome::<()>(Ok(()));
        assert!(recorded);
        assert!(warnings.is_empty());
    }

    #[test]
    fn table_fill_response_preserves_suggestions_and_serializes_ledger_failure() {
        let instruction = super::TableFillInstruction {
            op: "insert".to_string(),
            table: "tasks".to_string(),
            record_id: None,
            data: None,
        };
        let response = super::table_fill_response(
            Some("reasoning".to_string()),
            vec![instruction.clone()],
            Err(()),
        );

        assert_eq!(response.instructions, vec![instruction]);
        assert!(!response.token_usage_recorded);

        let value = serde_json::to_value(response).expect("serialize table fill response");
        assert_eq!(value["token_usage_recorded"], false);
        assert_eq!(
            value["warnings"],
            serde_json::json!([super::TABLE_FILL_TOKEN_USAGE_LEDGER_WARNING])
        );
    }

    #[test]
    fn table_fill_response_serializes_successful_ledger_write() {
        let response = super::table_fill_response(None, Vec::new(), Ok::<(), ()>(()));

        assert!(response.token_usage_recorded);
        assert!(response.warnings.is_empty());
    }

    #[test]
    fn table_fill_apply_response_exposes_embedding_partial_failure() {
        let record_id = Uuid::from_u128(0xA11CE);
        let response = super::table_fill_apply_result(
            vec![MemoryTableFillInstructionResult {
                index: 0,
                success: true,
                record_id: Some(record_id),
                error: None,
                typed_fields: serde_json::Map::new(),
            }],
            vec![MemoryTableFillEmbeddingInstructionResult {
                index: 0,
                table: "tasks".to_string(),
                record_id: Some(record_id),
                status: "embedding_error".to_string(),
                embedding_dim: None,
                token_usage_recorded: false,
                embedding_written: false,
                error: Some("embedding provider unavailable".to_string()),
                warnings: vec![],
            }],
        );

        assert_eq!(response.status, "partial_error");
        assert!(response.results[0].success);
        assert_eq!(response.embedding_results.len(), 1);
        assert_eq!(response.embedding_results[0].status, "embedding_error");
        assert_eq!(
            response.embedding_results[0].error.as_deref(),
            Some("embedding provider unavailable")
        );
    }

    #[test]
    fn table_fill_apply_response_keeps_warning_only_result_successful() {
        let response = super::table_fill_apply_result(
            vec![MemoryTableFillInstructionResult {
                index: 0,
                success: true,
                record_id: Some(Uuid::from_u128(0xCAFE)),
                error: None,
                typed_fields: serde_json::Map::new(),
            }],
            vec![MemoryTableFillEmbeddingInstructionResult {
                index: 0,
                table: "tasks".to_string(),
                record_id: Some(Uuid::from_u128(0xCAFE)),
                status: "embedded".to_string(),
                embedding_dim: Some(3),
                token_usage_recorded: false,
                embedding_written: true,
                error: None,
                warnings: vec!["usage ledger unavailable".to_string()],
            }],
        );

        assert_eq!(response.status, "ok");
        assert!(response.results[0].success);
        assert!(response.embedding_results[0].embedding_written);
        assert_eq!(response.embedding_results[0].warnings.len(), 1);
    }

    #[test]
    fn table_fill_embedding_config_errors_preserve_candidate_identity() {
        let record_id = Uuid::from_u128(0xBEEF);
        let errors = super::table_fill_embedding_config_errors(
            &[MemoryTableFillEmbeddingCandidate {
                index: 3,
                op: "insert".to_string(),
                table: "events".to_string(),
                record_id: Some(record_id),
                typed_fields: serde_json::Map::new(),
            }],
            "embedding configuration unavailable",
        );

        assert_eq!(errors.len(), 1);
        assert_eq!(errors[0].index, 3);
        assert_eq!(errors[0].table, "events");
        assert_eq!(errors[0].record_id, Some(record_id));
        assert_eq!(errors[0].status, "embedding_error");
        assert_eq!(
            errors[0].error.as_deref(),
            Some("embedding configuration unavailable")
        );
    }

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000004201").expect("uuid should parse"),
            email: "memory@example.com".to_string(),
            username: "memory".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    fn ts(value: &str) -> DateTime<Utc> {
        DateTime::parse_from_rfc3339(value)
            .expect("timestamp should parse")
            .with_timezone(&Utc)
    }

    #[test]
    fn writeback_status_key_matches_python_redis_shape() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000123").expect("uuid should parse");

        assert_eq!(
            writeback_status_key(user_id, "message-42"),
            "memory_writeback:00000000-0000-0000-0000-000000000123:message-42"
        );
    }

    #[test]
    fn writeback_status_payload_defaults_missing_detail_to_object() {
        let response = parse_writeback_status_payload(r#"{"step":"embedding","status":"running"}"#)
            .expect("missing detail should default to empty object");

        assert_eq!(response.step, "embedding");
        assert_eq!(response.status, "running");
        assert_eq!(response.detail, json!({}));
    }

    #[test]
    fn writeback_status_payload_rejects_non_object_detail_like_python_404_path() {
        let error = parse_writeback_status_payload(
            r#"{"step":"embedding","status":"running","detail":"invalid"}"#,
        )
        .expect_err("non-object detail should fail parsing");

        assert!(error.to_string().contains("writeback status detail"));
    }

    #[test]
    fn writeback_progress_channel_matches_python_pubsub_shape() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000123").expect("uuid should parse");

        assert_eq!(
            writeback_progress_channel(user_id, "message-42"),
            "writeback_progress:00000000-0000-0000-0000-000000000123:message-42"
        );
    }

    #[test]
    fn writeback_progress_event_data_preserves_python_json_shape() {
        let response = parse_writeback_status_payload(
            r#"{"step":"store","status":"running","detail":{"rows":2}}"#,
        )
        .expect("payload should parse");

        let data = writeback_progress_event_data(&response);
        let value: Value = serde_json::from_str(&data).expect("event data should be json");
        assert_eq!(
            value,
            json!({"step":"store","status":"running","detail":{"rows":2}})
        );
    }

    #[test]
    fn writeback_progress_done_snapshot_finishes_stream_like_python() {
        let response =
            parse_writeback_status_payload(r#"{"step":"done","status":"completed","detail":{}}"#)
                .expect("done payload should parse");

        assert!(writeback_progress_should_finish(&response));
    }

    fn sample_vector_row() -> VectorRow {
        VectorRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000421").expect("uuid should parse"),
            content: "line one\nline two".to_string(),
            source_type: "chat".to_string(),
            chunk_metadata: Some("turns=2".to_string()),
            user_profile_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000422").expect("uuid should parse"),
            ),
            source_message_ids: Some(json!(["00000000-0000-0000-0000-000000000423"])),
            created_at: ts("2026-01-01T00:00:00Z"),
        }
    }

    fn sample_table_scheme_row() -> TableSchemeRow {
        TableSchemeRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000431").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
            user_id: sample_user().id,
            name: "默认表格方案".to_string(),
            description: Some("系统默认".to_string()),
            is_system: true,
            tables: json!({
                "tasks": {
                    "display_name": "任务",
                    "description": "",
                    "single_row": false,
                    "columns": [],
                    "rules": {"init": "", "insert": "", "update": "", "delete": ""},
                    "checks": ""
                }
            }),
        }
    }

    fn sample_table_fill_scheme_row() -> TableFillSchemeRow {
        let scheme_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000441").expect("uuid should parse");

        TableFillSchemeRow {
            id: scheme_id,
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
            user_id: sample_user().id,
            name: "默认填表方案".to_string(),
            prompt_text: "".to_string(),
            temperature: 0.3,
            is_default: true,
            blocks: json!([
                {
                    "id": "00000000-0000-0000-0000-000000000442",
                    "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-02T00:00:00Z",
                    "scheme_id": scheme_id,
                    "role": "system",
                    "title": "规则",
                    "content": "仅输出 JSON 指令。",
                    "enabled": true,
                    "order_no": 0
                }
            ]),
        }
    }

    fn sample_auto_fill_config_row() -> AutoFillConfigRow {
        AutoFillConfigRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000451").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-02T00:00:00Z"),
            user_id: sample_user().id,
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000452")
                .expect("uuid should parse"),
            enabled: true,
            scheme_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000453").expect("uuid should parse"),
            ),
            table_scheme_id: Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000454").expect("uuid should parse"),
            ),
            context_depth: 5,
            update_frequency: 2,
            table_configs: json!({
                "chat_summaries": {"enabled": true, "context_depth": 7, "update_frequency": null},
                "tasks": {"enabled": false}
            }),
        }
    }

    fn sample_memory_audit_log_row() -> MemoryAuditLogRow {
        MemoryAuditLogRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000455").expect("uuid should parse"),
            table_name: "world_anchor".to_string(),
            record_id: Uuid::parse_str("00000000-0000-0000-0000-000000000452")
                .expect("uuid should parse"),
            source: "message_delete_stale".to_string(),
            change_patch: Some(json!({"status": "stale", "reason": "message_deleted"})),
            created_at: ts("2026-01-03T00:00:00Z"),
        }
    }

    fn sample_memory_visibility_config_row() -> MemoryVisibilityConfigRow {
        MemoryVisibilityConfigRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000456").expect("uuid should parse"),
            table_name: "world_anchor".to_string(),
            visible: true,
        }
    }

    fn sample_memory_health_events() -> BTreeMap<String, MemoryHealthEventRow> {
        BTreeMap::from([
            (
                "world_anchor".to_string(),
                MemoryHealthEventRow {
                    table_name: "world_anchor".to_string(),
                    source: "message_delete_stale".to_string(),
                    change_patch: Some(json!({"status": "stale", "reason": "message_deleted"})),
                    created_at: ts("2026-01-03T00:00:00Z"),
                },
            ),
            (
                "mental_state".to_string(),
                MemoryHealthEventRow {
                    table_name: "mental_state".to_string(),
                    source: "rebuild_clear".to_string(),
                    change_patch: Some(json!({"status": "healthy", "reason": "rebuild_completed"})),
                    created_at: ts("2026-01-04T00:00:00Z"),
                },
            ),
        ])
    }

    fn sample_memory_record_row() -> MemoryRecordRow {
        MemoryRecordRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000461").expect("uuid should parse"),
            user_id: sample_user().id,
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000462")
                .expect("uuid should parse"),
            content: Some(json!({"note": "warm"})),
            version: 3,
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: Some(ts("2026-01-02T00:00:00Z")),
            name: Some("Mika".to_string()),
            relationship: Some("friend".to_string()),
            description: Some("Kind and curious".to_string()),
            recent_dynamics: Some("trust building".to_string()),
            title: None,
            status: None,
            summary: None,
            source_date: None,
            event_date: None,
            recent_life_track: None,
            conversation_id: None,
            turn_start: None,
            turn_end: None,
        }
    }

    #[test]
    fn memory_support_public_handler_prep_matches_python_response_shape() {
        let audit = response_from_memory_audit_log_row(sample_memory_audit_log_row());
        assert_eq!(audit.table_name, "world_anchor");
        assert_eq!(audit.source, "message_delete_stale");
        assert_eq!(
            audit.change_patch.as_ref().expect("patch")["reason"],
            json!("message_deleted")
        );

        let visibility =
            response_from_memory_visibility_config_row(sample_memory_visibility_config_row());
        assert_eq!(visibility.table_name, "world_anchor");
        assert!(visibility.visible);

        let character_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000452").expect("uuid should parse");
        let health =
            response_from_memory_health_events(character_id, &sample_memory_health_events());
        assert_eq!(health.character_id, character_id);
        assert!(health.is_stale);
        assert_eq!(health.stale_tables, vec!["world_anchor"]);
        assert_eq!(health.tables.len(), 2);
        assert_eq!(health.tables[0].table_name, "world_anchor");
        assert_eq!(health.tables[0].status, "stale");
        assert_eq!(health.tables[0].reason.as_deref(), Some("message_deleted"));
        assert_eq!(health.tables[1].table_name, "mental_state");
        assert_eq!(health.tables[1].status, "healthy");
    }

    #[test]
    fn memory_support_public_handler_queries_match_python_health_audit_visibility() {
        let health_query = memory_health_latest_events_query();
        assert!(health_query.contains("FROM memory_audit_log"));
        assert!(
            health_query
                .contains("table_name IN ('world_anchor', 'mental_state', 'chat_summaries')")
        );
        assert!(health_query.contains("source IN ('message_delete_stale', 'rebuild_clear')"));
        assert!(health_query.contains("ORDER BY table_name, created_at DESC, id DESC"));

        let rebuild_query = memory_health_completed_rebuild_job_query();
        assert!(rebuild_query.contains("FROM async_jobs"));
        assert!(rebuild_query.contains("job_type = 'memory_rebuild'"));
        assert!(rebuild_query.contains("status = 'completed'"));
        assert!(rebuild_query.contains("payload->>'character_id' = $2"));
        assert!(rebuild_query.contains("SELECT id, payload, result, updated_at"));

        let clear_query = memory_health_clear_audit_insert_query();
        assert!(clear_query.contains("INSERT INTO memory_audit_log"));
        assert!(clear_query.contains("'rebuild_clear'"));

        let audit_query = memory_audit_log_list_base_query();
        assert!(audit_query.contains("FROM memory_audit_log"));
        assert!(audit_query.contains("WHERE user_id = "));
        let mut audit_builder = QueryBuilder::new(audit_query);
        audit_builder.push_bind(sample_user().id);
        super::push_memory_audit_log_pagination(&mut audit_builder, 50, 0);
        assert!(
            audit_builder
                .sql()
                .contains("ORDER BY created_at DESC, id DESC LIMIT")
        );

        assert!(memory_visibility_config_list_query().contains("ORDER BY table_name"));
        assert!(
            memory_visibility_config_insert_query()
                .contains("INSERT INTO memory_visibility_config")
        );
        assert!(
            memory_visibility_config_update_query()
                .contains("SET visible = $1, updated_at = NOW()")
        );

        assert!(memory_rebuild_job_clears_stale_table_fill(
            &MemoryHealthRebuildJobRow {
                id: Uuid::new_v4(),
                payload: Some(json!({"mode": "table_fill"})),
                result: Some(json!({"status": "ok"})),
                updated_at: Some(ts("2026-01-05T00:00:00Z")),
            }
        ));
        assert!(memory_rebuild_job_clears_stale_table_fill(
            &MemoryHealthRebuildJobRow {
                id: Uuid::new_v4(),
                payload: Some(json!({"mode": "all"})),
                result: Some(json!({"table_fill": {"status": "ok"}})),
                updated_at: Some(ts("2026-01-05T00:00:00Z")),
            }
        ));
        assert!(!memory_rebuild_job_clears_stale_table_fill(
            &MemoryHealthRebuildJobRow {
                id: Uuid::new_v4(),
                payload: Some(json!({"mode": "table_fill"})),
                result: Some(json!({"status": "partial_error"})),
                updated_at: Some(ts("2026-01-05T00:00:00Z")),
            }
        ));
        assert!(!memory_rebuild_job_clears_stale_table_fill(
            &MemoryHealthRebuildJobRow {
                id: Uuid::new_v4(),
                payload: Some(json!({"mode": "table_fill"})),
                result: Some(json!({"status": "ok", "cancelled": true})),
                updated_at: Some(ts("2026-01-05T00:00:00Z")),
            }
        ));
        assert!(!memory_rebuild_job_clears_stale_table_fill(
            &MemoryHealthRebuildJobRow {
                id: Uuid::new_v4(),
                payload: Some(json!({"mode": "all"})),
                result: Some(json!({
                    "status": "cancelled",
                    "cancelled": true,
                    "table_fill": {"status": "ok"}
                })),
                updated_at: Some(ts("2026-01-05T00:00:00Z")),
            }
        ));
        assert!(!memory_rebuild_job_clears_stale_table_fill(
            &MemoryHealthRebuildJobRow {
                id: Uuid::new_v4(),
                payload: Some(json!({"mode": "all"})),
                result: Some(json!({"table_fill": {"status": "partial_error"}})),
                updated_at: Some(ts("2026-01-05T00:00:00Z")),
            }
        ));
        assert!(!memory_rebuild_job_clears_stale_table_fill(
            &MemoryHealthRebuildJobRow {
                id: Uuid::new_v4(),
                payload: Some(json!({"mode": "vectors"})),
                result: Some(json!({"status": "ok"})),
                updated_at: Some(ts("2026-01-05T00:00:00Z")),
            }
        ));
    }

    #[test]
    fn memory_record_public_handler_prep_matches_python_response_shape() {
        let response = response_from_memory_record_row(sample_memory_record_row());

        assert_eq!(response.content, Some(json!({"note": "warm"})));
        assert_eq!(response.version, 3);
        assert_eq!(response.name.as_deref(), Some("Mika"));
        assert_eq!(response.relationship.as_deref(), Some("friend"));
        assert_eq!(response.description.as_deref(), Some("Kind and curious"));
        assert_eq!(response.recent_dynamics.as_deref(), Some("trust building"));
        assert!(response.title.is_none());
        assert!(response.source_date.is_none());
        assert!(response.updated_at.is_some());
    }

    #[test]
    fn memory_record_public_handler_validates_table_and_query_bounds() {
        assert!(validate_memory_record_table_name("characters").is_ok());
        assert!(validate_memory_record_table_name("_custom_1").is_ok());
        assert_eq!(
            validate_memory_record_table_name("table-fill")
                .expect_err("hyphen rejected like Python regex")
                .status,
            StatusCode::BAD_REQUEST
        );
        assert_eq!(validated_record_limit(None).expect("default limit"), 20);
        assert_eq!(validated_record_limit(Some(9999)).expect("max limit"), 9999);
        assert_eq!(validated_record_offset(None).expect("default offset"), 0);
        assert_eq!(
            validated_record_limit(Some(0))
                .expect_err("invalid limit")
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        assert_eq!(
            validated_record_offset(Some(-1))
                .expect_err("invalid offset")
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
    }

    #[test]
    fn memory_record_public_handler_maps_builtin_and_custom_tables() {
        let characters =
            MemoryRecordTable::from_route_name("characters").expect("characters table");
        assert_eq!(characters.kind, MemoryRecordTableKind::Characters);
        assert_eq!(characters.sql_table(), "memory_characters");
        assert!(characters.is_vectorized());
        assert_eq!(characters.search_fields(), ["name", "description"]);
        assert!(characters.allows_field("recent_dynamics"));

        let world_anchor =
            MemoryRecordTable::from_route_name("world_anchor").expect("world_anchor table");
        assert!(world_anchor.is_single_row());
        assert!(world_anchor.allows_field("recent_life_track"));

        let custom = MemoryRecordTable::from_route_name("favorites").expect("custom table");
        assert_eq!(custom.kind, MemoryRecordTableKind::Generic);
        assert!(custom.is_generic());
        assert_eq!(custom.sql_table(), "memory_generic");
        assert!(!custom.allows_field("title"));
    }

    #[test]
    fn memory_record_public_handler_queries_match_python_tables_and_audits() {
        let character_select = memory_record_select_sql(
            MemoryRecordTable::from_route_name("characters").expect("characters table"),
        );
        assert!(character_select.contains("FROM memory_characters"));
        assert!(character_select.contains("name, relationship, description, recent_dynamics"));

        let chat_select = memory_record_select_sql(
            MemoryRecordTable::from_route_name("chat_summaries").expect("chat summaries table"),
        );
        assert!(chat_select.contains("FROM memory_chat_summaries"));
        assert!(chat_select.contains("NULL::timestamptz AS updated_at"));
        assert!(chat_select.contains("conversation_id, turn_start"));

        let generic_select = memory_record_select_sql(
            MemoryRecordTable::from_route_name("custom_notes").expect("custom table"),
        );
        assert!(generic_select.contains("FROM memory_generic"));
        assert!(memory_audit_insert_query().contains("INSERT INTO memory_audit_log"));
        assert!(memory_audit_insert_query().contains("record_id, source, change_patch"));
    }

    #[test]
    fn memory_record_insert_queries_write_python_side_version_defaults_explicitly() {
        for table_name in [
            "world_anchor",
            "mental_state",
            "characters",
            "tasks",
            "events",
        ] {
            let table = MemoryRecordTable::from_route_name(table_name).expect("builtin table");
            let insert_sql = memory_record_insert_sql(table);

            assert!(insert_sql.contains("INSERT INTO memory_"));
            assert!(insert_sql.contains("version"));
            assert!(insert_sql.contains(", 1)"));
        }

        let chat_summaries =
            MemoryRecordTable::from_route_name("chat_summaries").expect("chat summaries table");
        let chat_insert_sql = memory_record_insert_sql(chat_summaries);
        assert!(chat_insert_sql.contains("INSERT INTO memory_chat_summaries"));
        assert!(chat_insert_sql.contains("SELECT $1, $2, $3"));
        assert!(chat_insert_sql.contains("$9, 1"));

        let generic =
            MemoryRecordTable::from_route_name("custom_notes").expect("generic memory table");
        let generic_insert_sql = memory_record_insert_sql(generic);
        assert!(generic_insert_sql.contains("INSERT INTO memory_generic"));
        assert!(!generic_insert_sql.contains("version"));
    }

    #[test]
    fn chat_summary_insert_and_update_queries_enforce_conversation_owner_and_character() {
        let table =
            MemoryRecordTable::from_route_name("chat_summaries").expect("chat summaries table");
        let insert_sql = memory_record_insert_sql(table)
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");

        assert!(insert_sql.contains("FROM conversations"));
        assert!(insert_sql.contains("id = $7 AND user_id = $2 AND character_id = $3"));
        assert!(insert_sql.contains("FOR UPDATE"));
        assert!(insert_sql.contains("$7 IS NULL OR EXISTS"));

        let conversation_id = Uuid::new_v4();
        let user_id = Uuid::new_v4();
        let patch = MemoryRecordTypedPatch {
            conversation_id: FieldPatch::Present(Some(conversation_id)),
            ..MemoryRecordTypedPatch::default()
        };
        let record_id = Uuid::new_v4();
        let mut builder = QueryBuilder::new("");
        let enabled =
            push_chat_summary_rebind_lock_ctes(&mut builder, table, &patch, record_id, user_id);
        assert!(enabled);
        builder.push(
            "UPDATE memory_chat_summaries SET conversation_id = NULL \
             FROM target_scope WHERE target_scope.id = memory_chat_summaries.id",
        );
        push_chat_summary_rebind_scope(&mut builder, enabled);
        let update_sql = builder.sql();

        assert!(update_sql.contains("candidate_scope AS MATERIALIZED"));
        assert!(update_sql.contains("conversation_lock_scope AS MATERIALIZED"));
        assert!(update_sql.contains("target_scope AS MATERIALIZED"));
        assert!(update_sql.contains("message_scope AS MATERIALIZED"));
        assert!(update_sql.contains("FROM conversations AS scoped_conversation"));
        assert!(update_sql.contains("FROM chat_messages AS scoped_message"));
        assert!(update_sql.contains("scoped_message.deleted_at IS NULL"));
        assert!(update_sql.contains("ORDER BY scoped_conversation.id"));
        assert!(update_sql.contains("ORDER BY scoped_message.id"));
        assert!(update_sql.contains("IS NOT DISTINCT FROM"));
        assert_eq!(update_sql.matches("FOR UPDATE").count(), 3);
        let conversation_lock = update_sql
            .find("conversation_lock_scope AS MATERIALIZED")
            .expect("conversation lock");
        let target_lock = update_sql
            .find("target_scope AS MATERIALIZED")
            .expect("target lock");
        let message_lock = update_sql
            .find("message_scope AS MATERIALIZED")
            .expect("message lock");
        assert!(conversation_lock < target_lock);
        assert!(target_lock < message_lock);

        let mut null_builder = QueryBuilder::new("UPDATE memory_chat_summaries SET content = NULL");
        let null_patch = MemoryRecordTypedPatch {
            conversation_id: FieldPatch::Present(None),
            ..MemoryRecordTypedPatch::default()
        };
        assert!(!push_chat_summary_rebind_lock_ctes(
            &mut null_builder,
            table,
            &null_patch,
            record_id,
            user_id,
        ));
        assert!(!null_builder.sql().contains("scoped_conversation"));
        assert!(!null_builder.sql().contains("message_id_start"));
        assert!(!null_builder.sql().contains("message_id_end"));

        let mut absent_builder =
            QueryBuilder::new("UPDATE memory_chat_summaries SET content = NULL");
        assert!(!push_chat_summary_rebind_lock_ctes(
            &mut absent_builder,
            table,
            &MemoryRecordTypedPatch::default(),
            record_id,
            user_id,
        ));
        assert!(!absent_builder.sql().contains("scoped_conversation"));

        let error = chat_summary_conversation_not_found();
        assert_eq!(error.status, StatusCode::NOT_FOUND);
        assert_eq!(error.detail, "Conversation not found");
    }

    #[test]
    fn memory_record_search_query_builder_keeps_field_predicates_together() {
        let table = MemoryRecordTable::from_route_name("events").expect("events table");
        let mut builder = QueryBuilder::new(memory_record_select_sql(table));
        push_memory_record_scope(
            &mut builder,
            table,
            sample_user().id,
            Uuid::parse_str("00000000-0000-0000-0000-000000000462").expect("uuid should parse"),
            "events",
        );
        builder.push(" AND (");
        let mut separated = builder.separated(" OR ");
        for field in table.search_fields() {
            separated
                .push(*field)
                .push_unseparated(" ILIKE ")
                .push_bind_unseparated("%needle%");
        }
        builder.push(")");
        let sql = builder.sql();

        assert!(sql.contains("title ILIKE "));
        assert!(sql.contains(" OR description ILIKE "));
        assert!(!sql.contains("title OR ILIKE"));
        assert!(!sql.contains("description OR ILIKE"));
    }

    #[test]
    fn memory_record_public_handler_parses_python_compatible_payloads() {
        let map = request_object(json!({
            "content": {"mood": "warm"},
            "name": "Mika",
            "relationship": null,
            "event_date": "2026-01-03T04:05:06Z",
            "expected_version": 7
        }))
        .expect("object payload");

        assert_eq!(
            parse_content(&map).expect("content object"),
            json!({"mood": "warm"})
        );
        assert_eq!(parse_expected_version(&map).expect("expected version"), 7);

        let patch = parse_memory_record_typed_patch(&map).expect("typed patch parses");
        assert_eq!(patch.name, FieldPatch::Present(Some("Mika".to_string())));
        assert_eq!(patch.relationship, FieldPatch::Present(None));
        assert!(matches!(patch.event_date, FieldPatch::Present(Some(_))));
        assert_eq!(patch.title, FieldPatch::Absent);

        let invalid = request_object(json!({"content": "not-an-object"})).expect("object");
        assert_eq!(
            parse_content(&invalid)
                .expect_err("content must be object")
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
    }

    #[test]
    fn memory_vector_public_handler_prep_matches_python_response_shape() {
        let response = response_from_vector_row(sample_vector_row());

        assert_eq!(response.content, "line one\nline two");
        assert_eq!(response.content_preview, "line one line two");
        assert_eq!(response.source_type, "chat");
        assert_eq!(response.chunk_metadata.as_deref(), Some("turns=2"));
        assert_eq!(
            response.source_message_ids,
            Some(vec!["00000000-0000-0000-0000-000000000423".to_string()])
        );
    }

    #[test]
    fn memory_vector_public_handler_prep_preserves_preview_and_filters() {
        let long = "a".repeat(181);
        assert_eq!(build_vector_preview(&long), format!("{}…", "a".repeat(180)));
        assert_eq!(normalized_source_filter(Some(" ALL ")), None);
        assert_eq!(
            normalized_source_filter(Some(" Chat ")).as_deref(),
            Some("chat")
        );
        assert_eq!(
            normalize_source_message_ids(Some(json!(["one", 2]))),
            Some(vec!["one".to_string(), "2".to_string()])
        );
        assert!(normalize_source_message_ids(Some(json!({"id": "one"}))).is_none());
    }

    #[test]
    fn memory_vector_public_handler_prep_validates_query_bounds() {
        assert_eq!(validated_limit(None).expect("default limit"), 50);
        assert_eq!(validated_limit(Some(200)).expect("max limit"), 200);
        assert_eq!(validated_offset(None).expect("default offset"), 0);
        assert_eq!(validated_order(None).expect("default order"), "DESC");
        assert_eq!(validated_order(Some("asc")).expect("asc order"), "ASC");
        assert_eq!(
            validated_limit(Some(0)).expect_err("invalid limit").status,
            StatusCode::BAD_REQUEST
        );
        assert_eq!(
            validated_offset(Some(-1))
                .expect_err("invalid offset")
                .status,
            StatusCode::BAD_REQUEST
        );
        assert_eq!(
            validated_order(Some("sideways"))
                .expect_err("invalid order")
                .status,
            StatusCode::BAD_REQUEST
        );
    }

    #[test]
    fn memory_vector_public_handler_prep_names_read_only_query_shape() {
        let joined = format!(
            "{} {} {} {}",
            list_vectors_base_query(),
            vector_page_base_query(),
            vector_page_count_base_query(),
            vector_detail_base_query()
        );

        assert!(joined.contains("FROM chat_memory_vectors"));
        assert!(joined.contains("WHERE user_id = "));
        assert!(joined.contains("created_at"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[test]
    fn memory_vector_page_order_uses_id_as_a_stable_tiebreaker() {
        let mut ascending = QueryBuilder::<Postgres>::new(vector_page_base_query());
        push_vector_order(&mut ascending, "ASC");
        assert!(
            ascending
                .sql()
                .ends_with(" ORDER BY created_at ASC, id ASC")
        );

        let mut descending = QueryBuilder::<Postgres>::new(vector_page_base_query());
        push_vector_order(&mut descending, "DESC");
        assert!(
            descending
                .sql()
                .ends_with(" ORDER BY created_at DESC, id DESC")
        );
    }

    #[test]
    fn memory_vector_clear_public_handler_matches_python_side_effect_shape() {
        let delete_query = vector_clear_delete_query();
        assert!(delete_query.contains("DELETE FROM chat_memory_vectors"));
        assert!(delete_query.contains("user_id = $1"));
        assert!(delete_query.contains("character_id = $2"));

        let structured_embedding_queries = vector_clear_structured_embedding_queries();
        assert_eq!(structured_embedding_queries.len(), 3);
        assert!(structured_embedding_queries[0].contains("UPDATE memory_characters"));
        assert!(structured_embedding_queries[1].contains("UPDATE memory_events"));
        assert!(structured_embedding_queries[2].contains("UPDATE memory_tasks"));
        assert!(structured_embedding_queries.iter().all(|query| {
            query.contains("SET embedding = NULL")
                && query.contains("user_id = $1")
                && query.contains("character_id = $2")
                && query.contains("embedding IS NOT NULL")
        }));

        let reset_query = vector_clear_embedding_lock_reset_query();
        assert!(reset_query.contains("UPDATE ai_characters"));
        assert!(reset_query.contains("embedding_model = NULL"));
        assert!(reset_query.contains("embedding_dim = 4096"));
        assert!(reset_query.contains("id = $1"));
        assert!(reset_query.contains("user_id = $2"));

        let audit_query = vector_clear_audit_insert_query();
        assert!(audit_query.contains("INSERT INTO memory_audit_log"));
        assert!(audit_query.contains("'chat_memory_vectors'"));
        assert!(audit_query.contains("'user_vector_clear'"));
        assert!(audit_query.contains("change_patch"));
    }

    #[test]
    fn table_scheme_public_handler_prep_matches_python_response_shape() {
        let response = response_from_table_scheme_row(sample_table_scheme_row());

        assert_eq!(response.name, "默认表格方案");
        assert_eq!(response.description.as_deref(), Some("系统默认"));
        assert!(response.is_system);
        assert_eq!(response.tables["tasks"]["display_name"], "任务");
    }

    #[test]
    fn table_scheme_public_handler_covers_default_materialization_and_crud_query_shape() {
        let query = format!(
            "{} {} {} {} {} {} {}",
            system_table_schemes_query(),
            insert_default_table_scheme_query(),
            demote_table_scheme_query(),
            table_scheme_by_id_query(),
            insert_table_scheme_query(),
            delete_table_scheme_query(),
            table_schemes_query(),
        );

        assert!(query.contains("FROM table_schemes"));
        assert!(query.contains("WHERE user_id = $1"));
        assert!(query.contains("ORDER BY is_system DESC, created_at"));
        assert!(query.contains("INSERT INTO table_schemes"));
        assert!(query.contains("UPDATE table_schemes SET is_system = FALSE"));
        assert!(query.contains("DELETE FROM table_schemes"));
        assert!(query.contains("RETURNING id, created_at, updated_at"));
        assert_eq!(
            validate_table_scheme_name("")
                .expect_err("empty name")
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        assert_eq!(
            validate_table_scheme_name(&"a".repeat(101))
                .expect_err("long name")
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        assert!(validate_table_scheme_tables(&json!({"tasks": {}})).is_ok());
        assert_eq!(
            validate_table_scheme_tables(&json!([]))
                .expect_err("array tables")
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );
        assert_eq!(
            default_table_scheme_tables()
                .expect("default table scheme")
                .as_object()
                .expect("object")
                .len(),
            6
        );
    }

    #[test]
    fn table_fill_scheme_public_handler_prep_matches_python_response_shape() {
        let response = response_from_table_fill_scheme_row(sample_table_fill_scheme_row())
            .expect("sample JSON blocks should parse");

        assert_eq!(response.name, "默认填表方案");
        assert_eq!(response.prompt_text, "");
        assert_eq!(response.temperature, 0.3);
        assert!(response.is_default);
        assert_eq!(response.blocks.len(), 1);
        assert_eq!(response.blocks[0].title, "规则");
        assert_eq!(response.blocks[0].order_no, 0);
    }

    #[test]
    fn table_fill_scheme_public_handler_prep_is_existing_rows_read_only_query_shape() {
        let query = table_fill_schemes_query();

        assert!(query.contains("FROM table_fill_schemes s"));
        assert!(query.contains("LEFT JOIN table_fill_scheme_blocks b ON b.scheme_id = s.id"));
        assert!(query.contains("WHERE s.user_id = $1"));
        assert!(query.contains("ORDER BY s.created_at"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
    }

    #[test]
    fn auto_fill_config_public_handler_prep_matches_python_response_shape() {
        let response = response_from_auto_fill_config_row(sample_auto_fill_config_row())
            .expect("sample auto-fill config should materialize");

        assert!(response.enabled);
        assert_eq!(response.context_depth, 5);
        assert_eq!(response.update_frequency, 2);
        assert_eq!(
            response
                .table_configs
                .get("chat_summaries")
                .expect("chat summaries config")
                .context_depth,
            Some(7)
        );
        assert!(
            !response
                .table_configs
                .get("tasks")
                .expect("tasks config")
                .enabled
        );
        assert_eq!(
            response
                .table_configs
                .get("tasks")
                .expect("tasks config")
                .context_depth,
            None
        );
    }

    #[test]
    fn auto_fill_config_public_handler_normalizes_chat_summaries_like_python_service() {
        let mut configs = BTreeMap::new();
        configs.insert(
            "chat_summaries".to_string(),
            TableAutoFillConfig {
                enabled: false,
                context_depth: Some(3),
                update_frequency: Some(1),
            },
        );
        configs.insert(
            "tasks".to_string(),
            TableAutoFillConfig {
                enabled: false,
                context_depth: None,
                update_frequency: None,
            },
        );

        let normalized = normalize_auto_fill_table_configs(configs);

        assert!(
            normalized
                .get("chat_summaries")
                .expect("chat summaries config")
                .enabled
        );
        assert!(!normalized.get("tasks").expect("tasks config").enabled);
        assert_eq!(
            table_configs_to_json(normalized)["chat_summaries"]["enabled"],
            json!(true)
        );
    }

    #[test]
    fn auto_fill_config_public_handler_validates_python_bounds() {
        let valid = AutoFillConfigUpsertRequest {
            enabled: true,
            scheme_id: None,
            table_scheme_id: None,
            context_depth: default_auto_fill_context_depth(),
            update_frequency: default_auto_fill_update_frequency(),
            table_configs: BTreeMap::from([(
                "tasks".to_string(),
                TableAutoFillConfig {
                    enabled: true,
                    context_depth: Some(200),
                    update_frequency: Some(100),
                },
            )]),
        };
        assert!(validate_auto_fill_config_upsert(&valid).is_ok());

        let invalid_global_depth = AutoFillConfigUpsertRequest {
            context_depth: 0,
            ..valid
        };
        assert_eq!(
            validate_auto_fill_config_upsert(&invalid_global_depth)
                .expect_err("invalid global context depth")
                .status,
            StatusCode::UNPROCESSABLE_ENTITY
        );

        let invalid_table_frequency = AutoFillConfigUpsertRequest {
            enabled: true,
            scheme_id: None,
            table_scheme_id: None,
            context_depth: 3,
            update_frequency: 1,
            table_configs: BTreeMap::from([(
                "tasks".to_string(),
                TableAutoFillConfig {
                    enabled: true,
                    context_depth: None,
                    update_frequency: Some(101),
                },
            )]),
        };
        let err = validate_auto_fill_config_upsert(&invalid_table_frequency)
            .expect_err("invalid per-table update frequency");
        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert!(
            err.detail
                .contains("table_configs.tasks.update_frequency must be between 1 and 100")
        );

        assert!(table_configs_from_json(json!({"tasks": true})).is_ok());
        assert_eq!(
            table_configs_from_json(json!([]))
                .expect_err("non-object table configs")
                .status,
            StatusCode::INTERNAL_SERVER_ERROR
        );
    }

    #[test]
    fn auto_fill_config_public_handler_queries_match_python_upsert_contract() {
        let select_query = auto_fill_config_query();
        assert!(select_query.contains("FROM auto_fill_configs"));
        assert!(select_query.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(select_query.contains("table_configs"));

        let upsert_query = auto_fill_config_upsert_query();
        assert!(upsert_query.contains("INSERT INTO auto_fill_configs"));
        assert!(upsert_query.contains("ON CONFLICT ON CONSTRAINT uq_autofill_user_character"));
        assert!(upsert_query.contains("table_configs = EXCLUDED.table_configs"));
        assert!(upsert_query.contains("updated_at = NOW()"));
        assert!(!upsert_query.contains("auto_fill_if_due"));
    }

    #[test]
    fn auto_fill_config_public_handler_maps_ownership_failures_before_upsert() {
        for (error, expected_message) in [
            (
                crate::MemoryTableFillAutoConfigPreflightError::CharacterNotFound,
                "Ai Character not found",
            ),
            (
                crate::MemoryTableFillAutoConfigPreflightError::SchemeNotFound,
                "Scheme not found",
            ),
            (
                crate::MemoryTableFillAutoConfigPreflightError::TableSchemeNotFound,
                "Table scheme not found",
            ),
        ] {
            let mapped = map_auto_fill_config_ownership_error(error);
            assert_eq!(mapped.status, StatusCode::NOT_FOUND);
            assert_eq!(mapped.detail, expected_message);
        }
    }

    #[tokio::test]
    async fn list_memory_vectors_valid_request_reaches_db_pool_boundary() {
        let err = list_vectors(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000420").expect("uuid should parse"),
            ),
            Query(VectorListQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn memory_record_handlers_validate_then_reach_db_pool_boundary() {
        let character_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000463").expect("uuid should parse");
        let record_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000464").expect("uuid should parse");

        let list_err = list_memory_records(
            Path(MemoryRecordPath {
                table_name: "characters".to_string(),
                id: character_id,
            }),
            Query(MemoryRecordListQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid list should reach db pool boundary");
        assert_eq!(list_err.detail, "database pool not configured");

        let search_err = search_memory_records(
            Path(MemoryRecordCharacterPath {
                table_name: "characters".to_string(),
                character_id,
            }),
            Query(MemoryRecordSearchQuery {
                q: Some("Mika".to_string()),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid search should reach db pool boundary");
        assert_eq!(search_err.detail, "database pool not configured");

        let create_err = create_memory_record(
            Path(MemoryRecordPath {
                table_name: "characters".to_string(),
                id: character_id,
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(json!({"content": {}, "name": "Mika"})),
        )
        .await
        .expect_err("valid create should reach db pool boundary");
        assert_eq!(create_err.detail, "database pool not configured");

        let update_err = update_memory_record(
            Path(MemoryRecordPath {
                table_name: "characters".to_string(),
                id: record_id,
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(json!({"content": {}, "description": "updated"})),
        )
        .await
        .expect_err("valid update should reach db pool boundary");
        assert_eq!(update_err.detail, "database pool not configured");

        let delete_err = delete_memory_record(
            Path(MemoryRecordPath {
                table_name: "characters".to_string(),
                id: record_id,
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary");
        assert_eq!(delete_err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn get_memory_vector_detail_valid_request_reaches_db_pool_boundary() {
        let err = get_vector_detail(
            Path(VectorDetailPath {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000420")
                    .expect("uuid should parse"),
                vector_id: Uuid::parse_str("00000000-0000-0000-0000-000000000421")
                    .expect("uuid should parse"),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_memory_vectors_page_valid_request_reaches_db_pool_boundary() {
        let err = list_vectors_page(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000420").expect("uuid should parse"),
            ),
            Query(VectorPageQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while handler remains unmounted");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn auto_fill_config_handlers_validate_then_reach_db_pool_boundary() {
        let character_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000452").expect("uuid should parse");

        let get_err = get_auto_fill_config(
            Path(AutoFillConfigPath { character_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid get should reach db pool boundary");
        assert_eq!(get_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(get_err.detail, "database pool not configured");

        let invalid_put_err = upsert_auto_fill_config(
            Path(AutoFillConfigPath { character_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(AutoFillConfigUpsertRequest {
                enabled: true,
                scheme_id: None,
                table_scheme_id: None,
                context_depth: 201,
                update_frequency: 1,
                table_configs: BTreeMap::new(),
            }),
        )
        .await
        .expect_err("invalid body should be rejected before db pool lookup");
        assert_eq!(invalid_put_err.status, StatusCode::UNPROCESSABLE_ENTITY);

        let valid_put_err = upsert_auto_fill_config(
            Path(AutoFillConfigPath { character_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(AutoFillConfigUpsertRequest {
                enabled: true,
                scheme_id: None,
                table_scheme_id: None,
                context_depth: 3,
                update_frequency: 1,
                table_configs: BTreeMap::new(),
            }),
        )
        .await
        .expect_err("valid put should reach db pool boundary");
        assert_eq!(valid_put_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(valid_put_err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn memory_support_handlers_validate_then_reach_db_pool_boundary() {
        let character_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000452").expect("uuid should parse");

        let health_err = get_memory_health(
            Path(MemorySupportCharacterPath { character_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid health request should reach db pool boundary");
        assert_eq!(health_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(health_err.detail, "database pool not configured");

        let audit_err = get_audit_log(
            Path(MemorySupportCharacterPath { character_id }),
            Query(MemoryAuditLogQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid audit request should reach db pool boundary");
        assert_eq!(audit_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(audit_err.detail, "database pool not configured");

        let invalid_audit_err = get_audit_log(
            Path(MemorySupportCharacterPath { character_id }),
            Query(MemoryAuditLogQuery {
                limit: Some(0),
                ..MemoryAuditLogQuery::default()
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("invalid audit pagination should fail before the db boundary");
        assert_eq!(invalid_audit_err.status, StatusCode::BAD_REQUEST);
        assert_eq!(invalid_audit_err.detail, "limit must be between 1 and 200");

        let visibility_get_err = get_visibility_config(
            Path(MemoryVisibilityConfigPath { character_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid visibility get should reach db pool boundary");
        assert_eq!(visibility_get_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(visibility_get_err.detail, "database pool not configured");

        let visibility_patch_err = update_visibility_config(
            Path(MemoryVisibilityConfigTablePath {
                character_id,
                table_name: "world_anchor".to_string(),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(VisibilityConfigUpdateRequest {
                visible: Some(false),
            }),
        )
        .await
        .expect_err("valid visibility patch should reach db pool boundary");
        assert_eq!(
            visibility_patch_err.status,
            StatusCode::INTERNAL_SERVER_ERROR
        );
        assert_eq!(visibility_patch_err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn clear_memory_vectors_valid_request_reaches_db_pool_boundary() {
        let err = clear_vectors(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000420").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid vector-clear request should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_table_schemes_valid_request_reaches_db_pool_boundary() {
        let err = list_table_schemes(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err(
            "valid table-scheme list request should reach db pool boundary while handler remains unmounted",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_table_fill_schemes_valid_request_reaches_db_pool_boundary() {
        let err = list_table_fill_schemes(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err(
            "valid table-fill scheme list request should reach db pool boundary while handler remains unmounted",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[test]
    fn table_fill_scheme_public_write_queries_match_python_tables() {
        assert!(insert_table_fill_scheme_query().contains("INSERT INTO table_fill_schemes"));
        assert!(insert_table_fill_scheme_query().contains("is_default"));
        assert!(
            insert_table_fill_scheme_block_query().contains("INSERT INTO table_fill_scheme_blocks")
        );
        assert!(table_fill_scheme_by_id_query().contains("LEFT JOIN table_fill_scheme_blocks"));
        assert!(table_fill_scheme_by_id_query().contains("WHERE s.id = $1 AND s.user_id = $2"));
        assert!(table_fill_scheme_ownership_query().contains("SELECT is_default"));
        assert!(
            table_fill_scheme_block_ownership_query()
                .contains("JOIN table_fill_schemes s ON s.id = b.scheme_id")
        );
        assert!(
            table_fill_scheme_block_by_id_query().contains("WHERE b.id = $1 AND s.user_id = $2")
        );
        assert_eq!(
            table_fill_scheme_delete_query(),
            "DELETE FROM table_fill_schemes WHERE id = $1 AND user_id = $2"
        );
        assert_eq!(
            table_fill_scheme_block_delete_query(),
            "DELETE FROM table_fill_scheme_blocks WHERE id = $1"
        );
    }

    #[test]
    fn table_fill_conversation_preflight_requires_owned_conversation() {
        let profile_id = Uuid::new_v4();

        assert_eq!(
            require_owned_table_fill_conversation(Some(None))
                .expect("owned conversation may have no bound profile"),
            None
        );
        assert_eq!(
            require_owned_table_fill_conversation(Some(Some(profile_id)))
                .expect("owned conversation profile should be returned"),
            Some(profile_id)
        );

        let err = require_owned_table_fill_conversation(None)
            .expect_err("missing or foreign conversation should be hidden");
        assert_eq!(err.status, StatusCode::NOT_FOUND);
        assert_eq!(err.detail, "Conversation not found");
        assert_eq!(
            table_fill_bound_profile_query(),
            "SELECT user_profile_id FROM conversations WHERE id = $1 AND user_id = $2 LIMIT 1"
        );
    }

    #[tokio::test]
    async fn create_table_fill_scheme_valid_request_reaches_db_pool_boundary() {
        let err = create_table_fill_scheme(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(TableFillSchemeCreateRequest {
                name: "自定义填表方案".to_string(),
                prompt_text: "main prompt".to_string(),
                temperature: 0.8,
                blocks: Some(vec![TableFillSchemeBlockCreateRequest {
                    role: "system".to_string(),
                    title: "规则".to_string(),
                    content: "content".to_string(),
                    enabled: true,
                    order_no: 0,
                }]),
            }),
        )
        .await
        .expect_err("valid table-fill scheme create should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_table_fill_scheme_rejects_invalid_block_role_before_db_pool() {
        let err = create_table_fill_scheme(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(TableFillSchemeCreateRequest {
                name: "自定义填表方案".to_string(),
                prompt_text: "main prompt".to_string(),
                temperature: 0.8,
                blocks: Some(vec![TableFillSchemeBlockCreateRequest {
                    role: "developer".to_string(),
                    title: "规则".to_string(),
                    content: "content".to_string(),
                    enabled: true,
                    order_no: 0,
                }]),
            }),
        )
        .await
        .expect_err("invalid role should be rejected before db pool lookup");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "role must be one of system, user, assistant");
    }

    #[tokio::test]
    async fn update_table_fill_scheme_rejects_invalid_temperature_before_db_pool() {
        let err = update_table_fill_scheme(
            Path(TableFillSchemePath {
                scheme_id: Uuid::parse_str("00000000-0000-0000-0000-000000000431")
                    .expect("uuid should parse"),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(TableFillSchemeUpdateRequest {
                name: None,
                prompt_text: None,
                temperature: Some(2.5),
            }),
        )
        .await
        .expect_err("invalid temperature should be rejected before db pool lookup");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "temperature must be between 0.0 and 2.0");
    }

    #[tokio::test]
    async fn update_table_fill_scheme_valid_request_reaches_db_pool_boundary() {
        let err = update_table_fill_scheme(
            Path(TableFillSchemePath {
                scheme_id: Uuid::parse_str("00000000-0000-0000-0000-000000000431")
                    .expect("uuid should parse"),
            }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(TableFillSchemeUpdateRequest {
                name: Some("新方案".to_string()),
                prompt_text: Some("new prompt".to_string()),
                temperature: Some(0.7),
            }),
        )
        .await
        .expect_err("valid table-fill scheme update should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn delete_and_duplicate_table_fill_scheme_reach_db_pool_boundary() {
        let scheme_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000431").expect("uuid should parse");

        let delete_err = delete_table_fill_scheme(
            Path(TableFillSchemePath { scheme_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid table-fill scheme delete should reach db pool boundary");
        assert_eq!(delete_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(delete_err.detail, "database pool not configured");

        let duplicate_err = duplicate_table_fill_scheme(
            Path(TableFillSchemePath { scheme_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid table-fill scheme duplicate should reach db pool boundary");
        assert_eq!(duplicate_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(duplicate_err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn table_fill_scheme_block_write_handlers_validate_then_reach_db_pool_boundary() {
        let scheme_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000431").expect("uuid should parse");
        let block_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000432").expect("uuid should parse");

        let create_err = create_table_fill_scheme_block(
            Path(TableFillSchemePath { scheme_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(TableFillSchemeBlockCreateRequest {
                role: "assistant".to_string(),
                title: "输出格式".to_string(),
                content: "content".to_string(),
                enabled: true,
                order_no: 1,
            }),
        )
        .await
        .expect_err("valid block create should reach db pool boundary");
        assert_eq!(create_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(create_err.detail, "database pool not configured");

        let update_err = update_table_fill_scheme_block(
            Path(TableFillSchemeBlockPath { block_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(TableFillSchemeBlockUpdateRequest {
                role: Some("user".to_string()),
                title: Some("用户上下文".to_string()),
                content: Some("updated".to_string()),
                enabled: Some(false),
                order_no: Some(2),
            }),
        )
        .await
        .expect_err("valid block update should reach db pool boundary");
        assert_eq!(update_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(update_err.detail, "database pool not configured");

        let delete_err = delete_table_fill_scheme_block(
            Path(TableFillSchemeBlockPath { block_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid block delete should reach db pool boundary");
        assert_eq!(delete_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(delete_err.detail, "database pool not configured");

        let reorder_err = reorder_table_fill_scheme_blocks(
            Path(TableFillSchemePath { scheme_id }),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            axum::Json(BlockReorderRequest {
                block_ids: vec![block_id],
            }),
        )
        .await
        .expect_err("valid block reorder should reach db pool boundary");
        assert_eq!(reorder_err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(reorder_err.detail, "database pool not configured");
    }
}
