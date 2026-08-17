use std::collections::{HashMap, HashSet};

use axum::{
    Json,
    extract::{Multipart, Path, Query, State},
    http::{HeaderName, StatusCode, header},
    response::{IntoResponse, Response},
};
use chrono::{DateTime, Duration, NaiveDate, NaiveDateTime, TimeZone, Utc};
use pgvector::Vector;
use serde::{Deserialize, Deserializer, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Postgres, QueryBuilder, Row, Transaction};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::{
    CandidateMemoryWritebackEmbedRequest, CandidateMessageContentRequest,
    CandidateTextGenerateRequest, CandidateWritePort, ConversationBranchSwitchPreflightError,
    ConversationBranchSwitchPreflightRequest, ConversationChatImportPreflightError,
    ConversationChatImportPreflightRequest, ConversationCreatePreflightRequest,
    ConversationDeletePreflightError, ConversationDeletePreflightRequest,
    ConversationMessageBatchDeletePreflightError, ConversationMessageBatchDeletePreflightRequest,
    ConversationMessageDeletePreflightError, ConversationMessageDeletePreflightRequest,
    ConversationMessageEditPreflightError, ConversationMessageEditPreflightRequest,
    ConversationMessageRegeneratePreflightError, ConversationMessageRegeneratePreflightRequest,
    ConversationMessageSendPreflightError, ConversationMessageSendPreflightRequest,
    ConversationUpdatePreflightError, ConversationUpdatePreflightRequest,
    app::AppState,
    character_memory_recall::{
        CharacterMemoryRecallConfigPayload, build_character_response_memory_recall_payload,
    },
    preflight_conversation_branch_switch, preflight_conversation_chat_import,
    preflight_conversation_create, preflight_conversation_delete,
    preflight_conversation_message_batch_delete, preflight_conversation_message_delete,
    preflight_conversation_message_edit, preflight_conversation_message_regenerate,
    preflight_conversation_message_send, preflight_conversation_update,
};
use blackbox_runtime_kernel::MemoryWritebackCommand;

#[derive(Debug, Deserialize, Default)]
pub struct ConversationsQuery {
    pub status_filter: Option<String>,
    pub character_id: Option<Uuid>,
}

#[derive(Debug, Deserialize, Default)]
pub struct MessagesQuery {
    pub before: Option<String>,
    pub limit: Option<i64>,
}

#[derive(Debug, Deserialize, Default)]
pub struct BranchesQuery {
    pub parent_id: Option<Uuid>,
}

#[derive(Debug, Deserialize)]
pub struct ConversationCreateRequest {
    pub character_id: Uuid,
    #[serde(default)]
    pub title: NullablePatchField<String>,
    #[serde(default)]
    pub user_profile_id: NullablePatchField<Uuid>,
}

#[derive(Debug, Deserialize)]
pub struct ConversationUpdateRequest {
    #[serde(default)]
    pub title: NullablePatchField<String>,
    #[serde(default)]
    pub status: NullablePatchField<String>,
    #[serde(default)]
    pub user_profile_id: NullablePatchField<Uuid>,
}

#[derive(Debug, Deserialize)]
pub struct BranchSwitchRequest {
    pub message_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct MessageEditRequest {
    pub content: String,
}

#[derive(Debug, Deserialize)]
pub struct MessageCreateRequest {
    pub content: Option<String>,
    pub parent_id: Option<Uuid>,
    pub sticker_id: Option<Uuid>,
    #[serde(default)]
    pub media_asset_ids: Vec<Uuid>,
}

#[derive(Debug, Deserialize)]
pub struct BatchDeleteFromHereRequest {
    pub message_id: Uuid,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct BatchDeleteResultResponse {
    pub deleted_count: u64,
}

#[derive(Debug, Deserialize, Default)]
pub struct ChatImportQuery {
    #[serde(rename = "format")]
    pub import_format: String,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct ChatImportResponse {
    pub imported_count: usize,
    pub skipped_count: usize,
    pub source_format: String,
    pub message: String,
}

#[derive(Debug, Clone)]
struct ImportedChatMessage {
    role: String,
    content: String,
    created_at: DateTime<Utc>,
    thinking: Option<String>,
    metadata: Value,
    swipe_alternatives: Vec<String>,
}

#[derive(Debug, Clone)]
struct ImportExistingMessage {
    id: Uuid,
    created_at: DateTime<Utc>,
    parent_id: Option<Uuid>,
    regen_group_id: Option<Uuid>,
    content: Option<String>,
}

#[derive(Debug, Clone)]
struct ImportPersistMessage {
    id: Uuid,
    role: String,
    content: String,
    created_at: DateTime<Utc>,
    parent_id: Option<Uuid>,
    regen_group_id: Option<Uuid>,
    is_active: bool,
    thinking: Option<String>,
    metadata: Value,
}

#[derive(Debug, Clone)]
struct ImportRegenSibling {
    id: Uuid,
    regen_group_id: Uuid,
}

#[derive(Debug, Clone, Default)]
struct ChatImportMergePlan {
    new_active_messages: Vec<ImportPersistMessage>,
    swipe_extra_messages: Vec<ImportPersistMessage>,
    existing_parent_updates: Vec<(Uuid, Option<Uuid>)>,
    existing_regen_sibling_parent_updates: Vec<(Uuid, Option<Uuid>)>,
    skipped_count: usize,
}

#[derive(Debug, Clone)]
struct ActiveChainItem {
    id: Uuid,
    created_at: DateTime<Utc>,
    parent_id: Option<Uuid>,
    regen_group_id: Option<Uuid>,
    is_existing: bool,
}

#[derive(Debug, Clone, Copy)]
struct ChatImportMergeStats {
    imported_count: usize,
    skipped_count: usize,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Default)]
pub enum NullablePatchField<T> {
    #[default]
    Missing,
    Null,
    Value(T),
}

impl<'de, T> Deserialize<'de> for NullablePatchField<T>
where
    T: Deserialize<'de>,
{
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        Option::<T>::deserialize(deserializer).map(|value| match value {
            Some(value) => Self::Value(value),
            None => Self::Null,
        })
    }
}

#[derive(Debug, Clone)]
struct ConversationRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    updated_at: DateTime<Utc>,
    character_id: Uuid,
    title: Option<String>,
    status: String,
    user_profile_id: Uuid,
    user_profile_name: Option<String>,
    last_message_content: Option<String>,
    message_count: i64,
}

#[derive(Debug, Clone)]
struct UserProfileBinding {
    id: Uuid,
}

#[derive(Debug, Clone)]
struct MessageRow {
    id: Uuid,
    created_at: DateTime<Utc>,
    conversation_id: Uuid,
    parent_id: Option<Uuid>,
    regen_group_id: Option<Uuid>,
    role: String,
    content: Option<String>,
    is_active: bool,
    is_deleted: bool,
    thinking: Option<String>,
    metadata: Option<Value>,
}

#[derive(Debug, Clone)]
struct OwnedMessageRow {
    message: MessageRow,
    character_id: Uuid,
}

#[derive(Debug, Clone)]
struct ConversationStreamContext {
    id: Uuid,
    character_id: Uuid,
    user_profile_id: Uuid,
    memory_recall_enabled: bool,
    memory_recall_visible_in_chat: bool,
    memory_recall_config: Option<Value>,
    memory_write_enabled: bool,
    memory_write_visible_in_chat: bool,
    generation_temperature: f64,
    generation_max_tokens: i32,
    reasoning_effort: Option<String>,
    enable_thinking: bool,
}

#[derive(Debug, Clone)]
struct StickerAttachment {
    media_asset_id: Uuid,
    metadata: Value,
}

#[derive(Debug, Clone)]
struct MessagePromptRow {
    role: String,
    content: String,
}

#[derive(Debug, Clone)]
struct MessageMediaRow {
    id: Uuid,
    message_id: Uuid,
    media_asset_id: Uuid,
    mime_type: String,
    filename: String,
    display_order: i32,
}

#[derive(Debug, Clone)]
struct ChatVectorRecallHit {
    content: String,
    source_message_ids: Vec<Uuid>,
}

#[derive(Debug, Clone)]
struct ChatSummaryRecallHit {
    conversation_id: Option<Uuid>,
    summary: String,
    turn_start: Option<i32>,
    turn_end: Option<i32>,
}

#[derive(Debug, Clone)]
struct ChatSummaryRecallRow {
    id: Uuid,
    conversation_id: Option<Uuid>,
    summary: String,
    turn_start: Option<i32>,
    turn_end: Option<i32>,
}

#[derive(Debug, Clone)]
struct SourceMessageTurnRow {
    conversation_id: Uuid,
    created_at: DateTime<Utc>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct ChunkContextSummaryHit {
    conversation_id: Option<Uuid>,
    summary: String,
    position: ChunkContextSummaryPosition,
    chunk_index: usize,
    turn_start: Option<i32>,
    turn_end: Option<i32>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum ChunkContextSummaryPosition {
    Before,
    After,
}

#[derive(Debug, Clone, Default)]
struct RustPublicStructuredRecallContext {
    world_anchor: Option<Value>,
    world_anchor_life_track: Option<String>,
    mental_state: Option<Value>,
    tasks: Vec<RustPublicStructuredTask>,
    characters: Vec<RustPublicStructuredCharacter>,
    events: Vec<RustPublicStructuredEvent>,
    loaded_tables: Vec<String>,
}

#[derive(Debug, Clone)]
struct RustPublicStructuredTask {
    title: String,
    status: String,
}

#[derive(Debug, Clone)]
struct RustPublicStructuredCharacter {
    name: String,
    relationship: Option<String>,
    recent_dynamics: Option<String>,
}

#[derive(Debug, Clone)]
struct RustPublicStructuredEvent {
    title: String,
    event_date: Option<DateTime<Utc>>,
}

#[derive(Debug, Clone)]
struct RustPublicMemoryRecallOutcome {
    prompt_context: Option<String>,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct ConversationResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
    pub character_id: Uuid,
    pub title: Option<String>,
    pub status: String,
    pub user_profile_id: Uuid,
    pub user_profile_name: String,
    pub last_message_content: Option<String>,
    pub message_count: i64,
}

#[derive(Debug, serde::Serialize, PartialEq, Eq)]
pub struct MediaAttachmentResponse {
    pub id: Uuid,
    pub media_asset_id: Uuid,
    pub mime_type: String,
    pub filename: String,
    pub display_order: i32,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct MessageResponse {
    pub id: Uuid,
    pub created_at: DateTime<Utc>,
    pub conversation_id: Uuid,
    pub parent_id: Option<Uuid>,
    pub regen_group_id: Option<Uuid>,
    pub role: String,
    pub content: Option<String>,
    pub is_active: bool,
    pub is_deleted: bool,
    pub thinking: Option<String>,
    pub metadata: Option<Value>,
    pub media: Vec<MediaAttachmentResponse>,
}

#[derive(Debug, serde::Serialize, PartialEq)]
pub struct MessagePageResponse {
    pub messages: Vec<MessageResponse>,
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
}

const EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL: &str = "LEFT JOIN LATERAL ( \
       WITH RECURSIVE effective_active_messages(id, conversation_id, parent_id, parts, created_at) AS ( \
         SELECT root.id, root.conversation_id, root.parent_id, root.parts, root.created_at \
         FROM chat_messages root \
         WHERE root.id = c.active_message_id AND root.conversation_id = c.id \
           AND root.deleted_at IS NULL \
         UNION ALL \
         SELECT parent.id, parent.conversation_id, parent.parent_id, parent.parts, parent.created_at \
         FROM chat_messages parent \
         JOIN effective_active_messages child ON child.parent_id = parent.id \
         WHERE parent.conversation_id = child.conversation_id AND parent.deleted_at IS NULL \
       ) \
       SELECT \
         (SELECT COALESCE((SELECT string_agg(part->>'text', '' ORDER BY part_index) \
                           FROM jsonb_array_elements(active.parts) WITH ORDINALITY AS item(part, part_index) \
                           WHERE part->>'type' = 'text'), '') \
          FROM effective_active_messages active \
          ORDER BY active.created_at DESC, active.id DESC LIMIT 1) AS last_message_content, \
         (SELECT COUNT(*)::BIGINT FROM effective_active_messages) AS message_count \
     ) active_stats ON TRUE ";

fn list_conversations_base_query() -> String {
    format!(
        "SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
     c.user_profile_id, up.username AS user_profile_name, \
     LEFT(active_stats.last_message_content, 100) AS last_message_content, \
     COALESCE(active_stats.message_count, 0)::BIGINT AS message_count \
     FROM conversations c \
     JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     {EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL} \
     WHERE c.user_id = "
    )
}

fn conversation_detail_query() -> String {
    format!(
        "SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
     c.user_profile_id, up.username AS user_profile_name, NULL::TEXT AS last_message_content, \
     COALESCE(active_stats.message_count, 0)::BIGINT AS message_count \
     FROM conversations c \
     LEFT JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     {EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL} \
     WHERE c.id = $1 AND c.user_id = $2 LIMIT 1"
    )
}

fn create_conversation_query() -> &'static str {
    "WITH inserted AS ( \
       INSERT INTO conversations (id, user_id, character_id, title, status, user_profile_id) \
       SELECT $1, $2, character.id, $4, 'active', $5 \
       FROM ai_characters character \
       WHERE character.id = $3 AND character.user_id = $2 \
       RETURNING id, created_at, updated_at, character_id, title, status, user_profile_id, user_id \
     ) \
     SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
       c.user_profile_id, up.username AS user_profile_name, NULL::TEXT AS last_message_content, \
       0::BIGINT AS message_count \
     FROM inserted c \
     JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id"
}

fn update_conversation_returning_select_suffix() -> String {
    format!(
        " RETURNING id, created_at, updated_at, character_id, title, status, user_profile_id, user_id \
     ) \
     SELECT c.id, c.created_at, c.updated_at, c.character_id, c.title, c.status, \
       c.user_profile_id, up.username AS user_profile_name, NULL::TEXT AS last_message_content, \
       COALESCE(active_stats.message_count, 0)::BIGINT AS message_count \
     FROM updated c \
     JOIN user_profiles up ON up.id = c.user_profile_id AND up.user_id = c.user_id \
     {EFFECTIVE_ACTIVE_MESSAGE_STATS_LATERAL}"
    )
}

fn conversation_delete_inventory_query() -> &'static str {
    "SELECT c.character_id, m.id AS message_id \
     FROM conversations c \
     LEFT JOIN chat_messages m ON m.conversation_id = c.id AND m.deleted_at IS NULL \
     WHERE c.id = $1 AND c.user_id = $2"
}

fn delete_conversation_query() -> &'static str {
    "DELETE FROM conversations WHERE id = $1 AND user_id = $2"
}

fn memory_health_stale_insert_query() -> &'static str {
    "INSERT INTO memory_audit_log \
     (id, user_id, character_id, table_name, record_id, source, change_patch, source_message_ids) \
     VALUES ($1, $2, $3, $4, $5, 'message_delete_stale', $6, $7)"
}

fn delete_vectors_by_message_ids_query() -> &'static str {
    "DELETE FROM chat_memory_vectors \
     WHERE user_id = $1 \
       AND source_message_ids IS NOT NULL \
       AND source_message_ids ?| $2::text[]"
}

fn table_memory_cleanup_tables() -> &'static [&'static str] {
    &[
        "memory_characters",
        "memory_tasks",
        "memory_chat_summaries",
        "memory_events",
        "memory_generic",
    ]
}

fn table_memory_delete_all_source_ids_query(table_name: &str) -> String {
    format!(
        "DELETE FROM {table_name} \
         WHERE user_id = $1 \
           AND character_id = $2 \
           AND source_message_ids IS NOT NULL \
           AND jsonb_typeof(source_message_ids) = 'array' \
           AND source_message_ids ?| $3::text[] \
           AND NOT EXISTS ( \
             SELECT 1 FROM jsonb_array_elements_text(source_message_ids) AS source_id(value) \
             WHERE NOT (source_id.value = ANY($3::text[])) \
           )"
    )
}

fn table_memory_remove_deleted_source_ids_query(table_name: &str) -> String {
    format!(
        "UPDATE {table_name} \
         SET source_message_ids = ( \
           SELECT COALESCE(jsonb_agg(source_id.value), '[]'::jsonb) \
           FROM jsonb_array_elements_text(source_message_ids) AS source_id(value) \
           WHERE NOT (source_id.value = ANY($3::text[])) \
         ) \
         WHERE user_id = $1 \
           AND character_id = $2 \
           AND source_message_ids IS NOT NULL \
           AND jsonb_typeof(source_message_ids) = 'array' \
           AND source_message_ids ?| $3::text[] \
           AND EXISTS ( \
             SELECT 1 FROM jsonb_array_elements_text(source_message_ids) AS source_id(value) \
             WHERE NOT (source_id.value = ANY($3::text[])) \
           )"
    )
}

fn message_page_base_query() -> &'static str {
    "WITH RECURSIVE effective_active_messages(id, conversation_id) AS ( \
       SELECT root.id, root.conversation_id FROM messages root \
       WHERE root.conversation_id = "
}

fn message_page_recursive_query() -> &'static str {
    " AND root.parent_id IS NULL \
       AND root.is_active = TRUE AND root.is_deleted = FALSE \
       UNION ALL \
       SELECT child.id, child.conversation_id FROM messages child \
       JOIN effective_active_messages parent \
         ON child.parent_id = parent.id \
        AND child.conversation_id = parent.conversation_id \
       WHERE child.is_active = TRUE AND child.is_deleted = FALSE \
     ) \
     SELECT message.id, message.created_at, message.conversation_id, message.parent_id, \
       message.regen_group_id, message.role, message.content, message.is_active, \
       message.is_deleted, message.thinking, message.metadata \
     FROM messages message \
     JOIN effective_active_messages active \
       ON message.id = active.id AND message.conversation_id = active.conversation_id \
     WHERE TRUE"
}

fn owned_message_base_query() -> &'static str {
    "SELECT m.id, m.created_at, m.conversation_id, m.parent_id, m.regen_group_id, \
     m.role, m.content, m.is_active, m.is_deleted, m.thinking, m.metadata, \
     c.character_id \
     FROM messages m \
     JOIN conversations c ON c.id = m.conversation_id \
     WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE \
     LIMIT 1"
}

fn conversation_stream_context_query() -> &'static str {
    "SELECT c.id, c.character_id, c.user_profile_id, \
       COALESCE(ch.memory_recall_enabled, FALSE) AS memory_recall_enabled, \
       COALESCE(ch.memory_recall_visible_in_chat, FALSE) AS memory_recall_visible_in_chat, \
       ch.memory_recall_config AS memory_recall_config, \
       COALESCE(ch.memory_write_enabled, FALSE) AS memory_write_enabled, \
       COALESCE(ch.memory_write_visible_in_chat, FALSE) AS memory_write_visible_in_chat, \
       COALESCE(ps.temperature, 0.7::DOUBLE PRECISION) AS generation_temperature, \
       COALESCE(ps.max_tokens, 4096) AS generation_max_tokens, \
       ps.reasoning_effort AS reasoning_effort, \
       COALESCE(ps.enable_thinking, FALSE) AS enable_thinking \
     FROM conversations c \
     LEFT JOIN ai_characters ch ON ch.id = c.character_id AND ch.user_id = c.user_id \
     LEFT JOIN prompt_schemes ps ON ps.id = ch.chat_scheme_id \
       AND ps.user_id = c.user_id AND ps.scope = 'chat' \
     WHERE c.id = $1 AND c.user_id = $2 LIMIT 1"
}

fn chat_vector_recall_base_query() -> &'static str {
    "SELECT content, source_message_ids \
     FROM chat_memory_vectors \
     WHERE user_id = "
}

fn recent_chat_summaries_recall_query() -> &'static str {
    "SELECT summary, conversation_id, turn_start, turn_end \
     FROM memory_chat_summaries \
     WHERE user_id = $1 \
       AND character_id = $2 \
       AND conversation_id = $3 \
       AND turn_end IS NOT NULL \
       AND turn_end <= $4 \
       AND turn_start >= $5 \
     ORDER BY turn_start DESC \
     LIMIT $6"
}

fn source_messages_for_chunk_context_query() -> &'static str {
    "SELECT id, conversation_id, created_at \
     FROM chat_messages \
     WHERE id::text = ANY($1::text[]) AND deleted_at IS NULL"
}

fn message_turn_counts_for_chunk_query() -> &'static str {
    "SELECT \
       (SELECT COUNT(*)::BIGINT FROM chat_messages \
        WHERE conversation_id = $1 AND deleted_at IS NULL AND created_at < $2) AS before_count, \
       (SELECT COUNT(*)::BIGINT FROM chat_messages \
        WHERE conversation_id = $1 AND deleted_at IS NULL AND created_at <= $3) AS through_count"
}

fn previous_chat_summary_for_chunk_query() -> &'static str {
    "SELECT id, summary, conversation_id, turn_start, turn_end \
     FROM memory_chat_summaries \
     WHERE user_id = $1 \
       AND character_id = $2 \
       AND conversation_id = $3 \
       AND turn_start IS NOT NULL \
       AND turn_end IS NOT NULL \
       AND turn_end < $4 \
     ORDER BY turn_end DESC \
     LIMIT 1"
}

fn next_chat_summary_for_chunk_query() -> &'static str {
    "SELECT id, summary, conversation_id, turn_start, turn_end \
     FROM memory_chat_summaries \
     WHERE user_id = $1 \
       AND character_id = $2 \
       AND conversation_id = $3 \
       AND turn_start IS NOT NULL \
       AND turn_end IS NOT NULL \
       AND turn_start > $4 \
     ORDER BY turn_start \
     LIMIT 1"
}

fn structured_recall_visibility_query() -> &'static str {
    "SELECT table_name, visible \
     FROM memory_visibility_config \
     WHERE user_id = $1 \
       AND character_id = $2 \
       AND table_name IN ('world_anchor', 'mental_state', 'characters', 'events', 'tasks')"
}

fn memory_world_anchor_recall_query() -> &'static str {
    "SELECT content, recent_life_track \
     FROM memory_world_anchor \
     WHERE user_id = $1 AND character_id = $2 \
     LIMIT 1"
}

fn memory_mental_state_recall_query() -> &'static str {
    "SELECT content \
     FROM memory_mental_state \
     WHERE user_id = $1 AND character_id = $2 \
     LIMIT 1"
}

fn memory_tasks_vector_recall_base_query() -> &'static str {
    "SELECT title, status \
     FROM memory_tasks \
     WHERE user_id = "
}

fn memory_characters_vector_recall_base_query() -> &'static str {
    "SELECT name, relationship, recent_dynamics \
     FROM memory_characters \
     WHERE user_id = "
}

fn memory_events_vector_recall_base_query() -> &'static str {
    "SELECT title, event_date \
     FROM memory_events \
     WHERE user_id = "
}

fn message_send_insert_user_query() -> &'static str {
    "INSERT INTO messages \
       (id, conversation_id, parent_id, role, content, is_active, is_deleted, metadata) \
     VALUES ($1, $2, $3, 'user', $4, TRUE, FALSE, $5) \
     RETURNING id, created_at, conversation_id, parent_id, regen_group_id, role, content, \
       is_active, is_deleted, thinking, metadata"
}

fn owned_conversation_lock_query() -> &'static str {
    "SELECT id FROM conversations WHERE id = $1 AND user_id = $2 FOR UPDATE"
}

fn message_send_parent_lock_query() -> &'static str {
    "SELECT id FROM messages \
     WHERE id = $1 AND conversation_id = $2 AND is_deleted = FALSE \
     FOR UPDATE"
}

fn message_send_sibling_lock_query() -> &'static str {
    "SELECT id FROM messages \
     WHERE conversation_id = $1 AND parent_id = $2 \
     ORDER BY id FOR UPDATE"
}

fn message_send_deactivate_siblings_query() -> &'static str {
    "UPDATE messages SET is_active = FALSE \
     WHERE conversation_id = $1 AND parent_id = $2 \
       AND id != $3 AND is_active = TRUE"
}

fn message_media_insert_query() -> &'static str {
    "INSERT INTO message_media (id, message_id, media_asset_id, display_order) \
     VALUES ($1, $2, $3, $4)"
}

fn sticker_attachment_query() -> &'static str {
    "SELECT s.media_asset_id, s.tags \
     FROM stickers s \
     JOIN sticker_packs sp ON sp.id = s.pack_id \
     WHERE s.id = $1 AND sp.user_id = $2 LIMIT 1"
}

fn message_history_prompt_rows_query() -> &'static str {
    "WITH RECURSIVE effective_active_messages(id, conversation_id, parent_id, role, parts, created_at) AS ( \
       SELECT root.id, root.conversation_id, root.parent_id, root.role, root.parts, root.created_at \
       FROM conversations conversation \
       JOIN chat_messages root ON root.id = conversation.active_message_id \
       WHERE conversation.id = $1 AND root.deleted_at IS NULL \
       UNION ALL \
       SELECT parent.id, parent.conversation_id, parent.parent_id, parent.role, parent.parts, parent.created_at \
       FROM chat_messages parent \
       JOIN effective_active_messages child ON child.parent_id = parent.id \
       WHERE parent.conversation_id = child.conversation_id AND parent.deleted_at IS NULL \
     ) \
     SELECT active.role, COALESCE(( \
       SELECT string_agg(part->>'text', '' ORDER BY part_index) \
       FROM jsonb_array_elements(active.parts) WITH ORDINALITY AS item(part, part_index) \
       WHERE part->>'type' = 'text' \
     ), '') AS content \
     FROM effective_active_messages active \
     ORDER BY active.created_at"
}

fn regenerate_group_update_query() -> &'static str {
    "UPDATE messages \
     SET regen_group_id = COALESCE(regen_group_id, $1) \
     WHERE id = $2 \
     RETURNING regen_group_id"
}

fn update_message_content_query() -> &'static str {
    "UPDATE messages \
     SET content = $1 \
     WHERE id = $2 \
     RETURNING id, created_at, conversation_id, parent_id, regen_group_id, role, content, \
       is_active, is_deleted, thinking, metadata"
}

fn soft_delete_message_query() -> &'static str {
    "UPDATE messages SET is_deleted = TRUE WHERE id = $1 AND is_deleted = FALSE"
}

fn batch_delete_inventory_query() -> &'static str {
    "SELECT id FROM messages \
     WHERE conversation_id = $1 AND is_deleted = FALSE AND created_at >= $2 \
     ORDER BY id FOR UPDATE"
}

fn batch_delete_update_query() -> &'static str {
    "UPDATE messages \
     SET is_deleted = TRUE \
     WHERE conversation_id = $1 AND id = ANY($2) AND is_deleted = FALSE"
}

const MAX_IMPORT_SIZE_BYTES: usize = 50 * 1024 * 1024;
const MAX_IMPORT_MESSAGES: usize = 10_000;
const MAX_SWIPE_ALTERNATIVES: usize = 50;

fn chat_import_existing_active_messages_query() -> &'static str {
    "WITH RECURSIVE effective_active_messages(id, conversation_id) AS ( \
       SELECT root.id, root.conversation_id FROM messages root \
       WHERE root.conversation_id = $1 \
         AND root.parent_id IS NULL \
         AND root.is_active = TRUE AND root.is_deleted = FALSE \
       UNION ALL \
       SELECT child.id, child.conversation_id FROM messages child \
       JOIN effective_active_messages parent \
         ON child.parent_id = parent.id \
        AND child.conversation_id = parent.conversation_id \
       WHERE child.is_active = TRUE AND child.is_deleted = FALSE \
     ) \
     SELECT message.id, message.created_at, message.parent_id, \
       message.regen_group_id, message.content \
     FROM messages message \
     JOIN effective_active_messages active \
       ON message.id = active.id AND message.conversation_id = active.conversation_id \
     ORDER BY message.created_at, message.id \
     FOR UPDATE OF message"
}

fn chat_import_regen_siblings_query() -> &'static str {
    "SELECT id, regen_group_id \
     FROM messages \
     WHERE conversation_id = $1 \
       AND regen_group_id = ANY($2::uuid[]) \
       AND is_deleted = FALSE \
       AND is_active = FALSE \
     ORDER BY id FOR UPDATE"
}

fn chat_import_insert_message_query() -> &'static str {
    "INSERT INTO messages \
       (id, conversation_id, parent_id, regen_group_id, role, content, is_active, is_deleted, metadata, thinking, created_at) \
     VALUES ($1, $2, $3, $4, $5, $6, $7, FALSE, $8, $9, $10)"
}

fn chat_import_update_parent_query() -> &'static str {
    "UPDATE messages SET parent_id = $1 WHERE id = $2"
}

fn activate_message_query() -> &'static str {
    "UPDATE messages \
     SET is_active = TRUE \
     WHERE id = $1 \
       AND conversation_id = $2 \
       AND parent_id IS NOT DISTINCT FROM $3 \
       AND is_deleted = FALSE \
     RETURNING id, created_at, conversation_id, parent_id, regen_group_id, role, content, \
       is_active, is_deleted, thinking, metadata"
}

fn switch_branch_sibling_lock_query() -> &'static str {
    "SELECT id FROM messages \
     WHERE conversation_id = $1 AND parent_id IS NOT DISTINCT FROM $2 \
     ORDER BY id FOR UPDATE"
}

fn switch_branch_deactivate_query() -> &'static str {
    "UPDATE messages SET is_active = FALSE \
     WHERE conversation_id = $1 \
       AND parent_id IS NOT DISTINCT FROM $2 \
       AND id != $3 \
       AND is_active = TRUE \
       AND is_deleted = FALSE"
}

fn message_branches_base_query() -> &'static str {
    "SELECT id, created_at, conversation_id, parent_id, regen_group_id, role, content, \
     is_active, is_deleted, thinking, metadata \
     FROM messages \
     WHERE conversation_id = "
}

fn normalized_import_format(value: &str) -> String {
    value.trim().to_ascii_lowercase()
}

fn parse_import_datetime(value: &str) -> Result<DateTime<Utc>, ApiError> {
    if value.chars().all(|ch| ch.is_ascii_digit()) && value.len() >= 10 {
        let millis = value
            .parse::<i64>()
            .map_err(|_| ApiError::bad_request(format!("Invalid numeric timestamp: {value:?}")))?;
        return DateTime::<Utc>::from_timestamp_millis(millis)
            .ok_or_else(|| ApiError::bad_request(format!("Invalid numeric timestamp: {value:?}")));
    }

    let normalized = value.replace('Z', "+00:00");
    if let Ok(parsed) = DateTime::parse_from_rfc3339(&normalized) {
        return Ok(parsed.with_timezone(&Utc));
    }
    if let Ok(naive) = NaiveDateTime::parse_from_str(&normalized, "%Y-%m-%dT%H:%M:%S%.f") {
        return Ok(Utc.from_utc_datetime(&naive));
    }
    if let Ok(naive) = NaiveDateTime::parse_from_str(&normalized, "%Y-%m-%d %H:%M:%S%.f") {
        return Ok(Utc.from_utc_datetime(&naive));
    }
    if let Ok(date) = NaiveDate::parse_from_str(&normalized, "%Y-%m-%d")
        && let Some(naive) = date.and_hms_opt(0, 0, 0)
    {
        return Ok(Utc.from_utc_datetime(&naive));
    }

    Err(ApiError::bad_request(format!(
        "Invalid datetime: {value:?}"
    )))
}

fn trim_json_string(value: Option<&Value>) -> Option<String> {
    value
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .map(ToOwned::to_owned)
}

fn parse_sillytavern_import(raw: &[u8]) -> Result<(Vec<ImportedChatMessage>, usize), ApiError> {
    let text = std::str::from_utf8(raw)
        .map_err(|err| ApiError::bad_request(format!("Invalid UTF-8: {err}")))?
        .trim_start_matches('\u{feff}');
    let lines = text.lines().collect::<Vec<_>>();
    if lines.is_empty() {
        return Err(ApiError::bad_request("Empty JSONL file"));
    }

    let mut imported = Vec::new();
    let mut skipped = 0usize;
    for line in lines.into_iter().skip(1) {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let obj: Value = serde_json::from_str(line)
            .map_err(|err| ApiError::bad_request(format!("Invalid JSON on line: {err}")))?;

        if obj
            .get("is_system")
            .and_then(Value::as_bool)
            .unwrap_or(false)
        {
            skipped += 1;
            continue;
        }

        let Some(content) = trim_json_string(obj.get("mes")) else {
            skipped += 1;
            continue;
        };

        let role = if obj.get("is_user").and_then(Value::as_bool).unwrap_or(false) {
            "user"
        } else {
            "assistant"
        }
        .to_string();

        let Some(send_date) = obj.get("send_date").and_then(Value::as_str) else {
            skipped += 1;
            continue;
        };
        let created_at = parse_import_datetime(send_date)?;

        let extra = obj.get("extra").and_then(Value::as_object);
        let thinking = extra
            .and_then(|extra| trim_json_string(extra.get("reasoning")))
            .filter(|value| !value.is_empty());
        let mut metadata = serde_json::Map::new();
        metadata.insert("source".to_string(), json!("sillytavern"));
        if let Some(model) = extra.and_then(|extra| extra.get("model")).cloned()
            && !model.is_null()
        {
            metadata.insert("model".to_string(), model);
        }

        let swipe_id = obj
            .get("swipe_id")
            .and_then(Value::as_u64)
            .and_then(|value| usize::try_from(value).ok())
            .unwrap_or(0);
        let swipe_alternatives = obj
            .get("swipes")
            .and_then(Value::as_array)
            .map(|swipes| {
                swipes
                    .iter()
                    .enumerate()
                    .filter_map(|(idx, value)| {
                        if idx == swipe_id {
                            return None;
                        }
                        trim_json_string(Some(value))
                    })
                    .take(MAX_SWIPE_ALTERNATIVES)
                    .collect::<Vec<_>>()
            })
            .unwrap_or_default();

        imported.push(ImportedChatMessage {
            role,
            content,
            created_at,
            thinking,
            metadata: Value::Object(metadata),
            swipe_alternatives,
        });

        if imported.len() >= MAX_IMPORT_MESSAGES {
            break;
        }
    }

    Ok((imported, skipped))
}

fn parse_lobehub_import(raw: &[u8]) -> Result<(Vec<ImportedChatMessage>, usize), ApiError> {
    let text = std::str::from_utf8(raw)
        .map_err(|err| ApiError::bad_request(format!("Invalid UTF-8: {err}")))?
        .trim_start_matches('\u{feff}');
    let data: Value = serde_json::from_str(text)
        .map_err(|err| ApiError::bad_request(format!("Invalid JSON: {err}")))?;

    let version = data.get("version").cloned().unwrap_or(Value::Null);
    if version.as_str() != Some("2.0") {
        return Err(ApiError::bad_request(format!(
            "Unsupported LobeHub export version: {version:?}. Only v2.0 is supported."
        )));
    }
    let messages = data
        .get("messages")
        .and_then(Value::as_array)
        .ok_or_else(|| ApiError::bad_request("Missing or invalid 'messages' array"))?;

    let mut imported = Vec::new();
    let mut skipped = 0usize;
    for obj in messages {
        let role_str = obj.get("role").and_then(Value::as_str).unwrap_or("");
        if role_str == "system" || role_str == "tool" {
            skipped += 1;
            continue;
        }
        if role_str == "assistant"
            && obj.get("tools").is_some()
            && trim_json_string(obj.get("content")).is_none()
        {
            skipped += 1;
            continue;
        }
        if role_str != "user" && role_str != "assistant" {
            skipped += 1;
            continue;
        }
        let Some(content) = trim_json_string(obj.get("content")) else {
            skipped += 1;
            continue;
        };
        let Some(created_at_str) = obj.get("createdAt").and_then(Value::as_str) else {
            skipped += 1;
            continue;
        };
        let created_at = parse_import_datetime(created_at_str)?;

        let thinking = match obj.get("reasoning") {
            Some(Value::Object(reasoning)) => trim_json_string(reasoning.get("content")),
            Some(Value::String(reasoning)) => {
                let trimmed = reasoning.trim();
                (!trimmed.is_empty()).then(|| trimmed.to_string())
            }
            _ => None,
        };
        let mut metadata = serde_json::Map::new();
        metadata.insert("source".to_string(), json!("lobehub"));
        if let Some(model) = obj.get("model").cloned()
            && !model.is_null()
        {
            metadata.insert("model".to_string(), model);
        }
        if let Some(provider) = obj.get("provider").cloned()
            && !provider.is_null()
        {
            metadata.insert("provider".to_string(), provider);
        }

        imported.push(ImportedChatMessage {
            role: role_str.to_string(),
            content,
            created_at,
            thinking,
            metadata: Value::Object(metadata),
            swipe_alternatives: Vec::new(),
        });

        if imported.len() >= MAX_IMPORT_MESSAGES {
            break;
        }
    }

    Ok((imported, skipped))
}

fn expected_import_extension(import_format: &str) -> Option<&'static str> {
    match import_format {
        "sillytavern" => Some(".jsonl"),
        "lobehub" => Some(".json"),
        _ => None,
    }
}

async fn read_chat_import_multipart_file(
    mut multipart: Multipart,
) -> Result<(String, Vec<u8>), ApiError> {
    while let Some(mut field) = multipart
        .next_field()
        .await
        .map_err(|err| ApiError::bad_request(format!("Invalid multipart upload: {err}")))?
    {
        if field.name() != Some("file") {
            continue;
        }

        let filename = field.file_name().unwrap_or("").to_ascii_lowercase();
        let mut raw = Vec::new();
        while let Some(chunk) = field
            .chunk()
            .await
            .map_err(|err| ApiError::bad_request(format!("Invalid multipart upload: {err}")))?
        {
            raw.extend_from_slice(&chunk);
            if raw.len() > MAX_IMPORT_SIZE_BYTES {
                return Err(ApiError::bad_request(
                    "File too large. Maximum size is 50 MB",
                ));
            }
        }
        return Ok((filename, raw));
    }

    Err(ApiError::unprocessable("Field required"))
}

fn parse_imported_messages(
    import_format: &str,
    raw: &[u8],
) -> Result<(Vec<ImportedChatMessage>, usize), ApiError> {
    match import_format {
        "sillytavern" => parse_sillytavern_import(raw),
        "lobehub" => parse_lobehub_import(raw),
        _ => Err(ApiError::bad_request("Unsupported import format")),
    }
}

fn map_chat_import_preflight_error(err: ConversationChatImportPreflightError) -> ApiError {
    match err {
        ConversationChatImportPreflightError::ConversationNotFound => {
            ApiError::not_found("Conversation not found")
        }
        ConversationChatImportPreflightError::InvalidFormat(_)
        | ConversationChatImportPreflightError::InvalidFilename { .. }
        | ConversationChatImportPreflightError::FileTooLarge
        | ConversationChatImportPreflightError::InvalidFileSize => {
            ApiError::bad_request(err.public_message())
        }
        ConversationChatImportPreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation chat import")
        }
    }
}

fn import_existing_message_from_pg(row: sqlx::postgres::PgRow) -> ImportExistingMessage {
    ImportExistingMessage {
        id: row.get("id"),
        created_at: row.get("created_at"),
        parent_id: row.get("parent_id"),
        regen_group_id: row.get("regen_group_id"),
        content: row.get("content"),
    }
}

fn import_regen_sibling_from_pg(row: sqlx::postgres::PgRow) -> Option<ImportRegenSibling> {
    row.get::<Option<Uuid>, _>("regen_group_id")
        .map(|regen_group_id| ImportRegenSibling {
            id: row.get("id"),
            regen_group_id,
        })
}

fn plan_chat_import_merge(
    existing: &[ImportExistingMessage],
    regen_siblings: &[ImportRegenSibling],
    imported: Vec<ImportedChatMessage>,
) -> ChatImportMergePlan {
    if imported.is_empty() {
        return ChatImportMergePlan::default();
    }

    let existing_fingerprints = existing
        .iter()
        .filter_map(|message| {
            message
                .content
                .as_deref()
                .map(str::trim)
                .filter(|content| !content.is_empty())
                .map(|content| (content.to_string(), message.created_at))
        })
        .collect::<HashSet<_>>();

    let mut unique_imported = Vec::new();
    let mut skipped_count = 0usize;
    for message in imported {
        if existing_fingerprints.contains(&(message.content.trim().to_string(), message.created_at))
        {
            skipped_count += 1;
        } else {
            unique_imported.push(message);
        }
    }

    if unique_imported.is_empty() {
        return ChatImportMergePlan {
            skipped_count,
            ..ChatImportMergePlan::default()
        };
    }

    let mut timestamp_counter = HashMap::<DateTime<Utc>, i64>::new();
    for message in existing {
        timestamp_counter.insert(message.created_at, 1);
    }
    for message in &mut unique_imported {
        let base_ts = message.created_at;
        let offset = timestamp_counter.get(&base_ts).copied().unwrap_or(0);
        if offset > 0 {
            message.created_at = base_ts + Duration::microseconds(offset);
        }
        timestamp_counter.insert(base_ts, offset + 1);
    }

    let mut new_active_messages = Vec::new();
    let mut swipe_extra_messages = Vec::new();
    for message in unique_imported {
        let active_id = Uuid::new_v4();
        let regen_group_id = (!message.swipe_alternatives.is_empty()).then(Uuid::new_v4);
        new_active_messages.push(ImportPersistMessage {
            id: active_id,
            role: message.role.clone(),
            content: message.content.clone(),
            created_at: message.created_at,
            parent_id: None,
            regen_group_id,
            is_active: true,
            thinking: message.thinking.clone(),
            metadata: message.metadata.clone(),
        });

        if let Some(regen_group_id) = regen_group_id {
            for alt_content in message.swipe_alternatives {
                swipe_extra_messages.push(ImportPersistMessage {
                    id: Uuid::new_v4(),
                    role: message.role.clone(),
                    content: alt_content,
                    created_at: message.created_at,
                    parent_id: None,
                    regen_group_id: Some(regen_group_id),
                    is_active: false,
                    thinking: None,
                    metadata: message.metadata.clone(),
                });
            }
        }
    }

    let sibling_map = regen_siblings.iter().fold(
        HashMap::<Uuid, Vec<Uuid>>::new(),
        |mut sibling_map, sibling| {
            sibling_map
                .entry(sibling.regen_group_id)
                .or_default()
                .push(sibling.id);
            sibling_map
        },
    );
    let mut active_chain = existing
        .iter()
        .map(|message| ActiveChainItem {
            id: message.id,
            created_at: message.created_at,
            parent_id: message.parent_id,
            regen_group_id: message.regen_group_id,
            is_existing: true,
        })
        .chain(new_active_messages.iter().map(|message| ActiveChainItem {
            id: message.id,
            created_at: message.created_at,
            parent_id: message.parent_id,
            regen_group_id: message.regen_group_id,
            is_existing: false,
        }))
        .collect::<Vec<_>>();
    active_chain.sort_by_key(|message| message.created_at);

    let mut existing_parent_updates = Vec::new();
    let mut existing_regen_sibling_parent_updates = Vec::new();
    let mut new_parent_map = HashMap::<Uuid, Option<Uuid>>::new();
    let mut previous_id = None;
    for message in active_chain {
        let next_parent_id = previous_id;
        if message.is_existing {
            if message.parent_id != next_parent_id {
                existing_parent_updates.push((message.id, next_parent_id));
                if let Some(regen_group_id) = message.regen_group_id
                    && let Some(sibling_ids) = sibling_map.get(&regen_group_id)
                {
                    existing_regen_sibling_parent_updates
                        .extend(sibling_ids.iter().copied().map(|id| (id, next_parent_id)));
                }
            }
        } else {
            new_parent_map.insert(message.id, next_parent_id);
        }
        previous_id = Some(message.id);
    }

    for message in &mut new_active_messages {
        message.parent_id = new_parent_map.get(&message.id).copied().flatten();
    }
    let swipe_parent_map = new_active_messages
        .iter()
        .filter_map(|message| {
            message
                .regen_group_id
                .map(|regen_group_id| (regen_group_id, message.parent_id))
        })
        .collect::<HashMap<_, _>>();
    for message in &mut swipe_extra_messages {
        if let Some(regen_group_id) = message.regen_group_id {
            message.parent_id = swipe_parent_map.get(&regen_group_id).copied().flatten();
        }
    }

    new_active_messages.sort_by_key(|message| message.created_at);
    swipe_extra_messages.sort_by_key(|message| message.created_at);

    ChatImportMergePlan {
        new_active_messages,
        swipe_extra_messages,
        existing_parent_updates,
        existing_regen_sibling_parent_updates,
        skipped_count,
    }
}

async fn insert_import_message(
    transaction: &mut sqlx::Transaction<'_, Postgres>,
    conversation_id: Uuid,
    message: &ImportPersistMessage,
) -> Result<(), sqlx::Error> {
    sqlx::query(chat_import_insert_message_query())
        .bind(message.id)
        .bind(conversation_id)
        .bind(message.parent_id)
        .bind(message.regen_group_id)
        .bind(&message.role)
        .bind(&message.content)
        .bind(message.is_active)
        .bind(&message.metadata)
        .bind(&message.thinking)
        .bind(message.created_at)
        .execute(&mut **transaction)
        .await?;
    Ok(())
}

async fn apply_chat_import_merge_plan(
    transaction: &mut sqlx::Transaction<'_, Postgres>,
    conversation_id: Uuid,
    plan: &ChatImportMergePlan,
) -> Result<ChatImportMergeStats, sqlx::Error> {
    for message in &plan.new_active_messages {
        insert_import_message(transaction, conversation_id, message).await?;
    }
    for message in &plan.swipe_extra_messages {
        insert_import_message(transaction, conversation_id, message).await?;
    }
    for (message_id, parent_id) in plan
        .existing_parent_updates
        .iter()
        .chain(plan.existing_regen_sibling_parent_updates.iter())
    {
        sqlx::query(chat_import_update_parent_query())
            .bind(parent_id)
            .bind(message_id)
            .execute(&mut **transaction)
            .await?;
    }

    Ok(ChatImportMergeStats {
        imported_count: plan.new_active_messages.len() + plan.swipe_extra_messages.len(),
        skipped_count: plan.skipped_count,
    })
}

async fn merge_imported_into_conversation(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
    imported: Vec<ImportedChatMessage>,
) -> Result<ChatImportMergeStats, ApiError> {
    let mut transaction = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to start chat import transaction"))?;
    let conversation_locked = sqlx::query_scalar::<_, Uuid>(owned_conversation_lock_query())
        .bind(conversation_id)
        .bind(user_id)
        .fetch_optional(&mut *transaction)
        .await
        .map_err(|_| ApiError::internal("Failed to lock conversation for chat import"))?
        .is_some();
    if !conversation_locked {
        return Err(ApiError::not_found("Conversation not found"));
    }

    if imported.is_empty() {
        transaction
            .commit()
            .await
            .map_err(|_| ApiError::internal("Failed to commit chat import"))?;
        return Ok(ChatImportMergeStats {
            imported_count: 0,
            skipped_count: 0,
        });
    }

    let existing = sqlx::query(chat_import_existing_active_messages_query())
        .bind(conversation_id)
        .fetch_all(&mut *transaction)
        .await
        .map_err(|_| ApiError::internal("Failed to load existing conversation messages"))?
        .into_iter()
        .map(import_existing_message_from_pg)
        .collect::<Vec<_>>();
    let existing_regen_group_ids = existing
        .iter()
        .filter_map(|message| message.regen_group_id)
        .collect::<Vec<_>>();
    let regen_siblings = if existing_regen_group_ids.is_empty() {
        Vec::new()
    } else {
        sqlx::query(chat_import_regen_siblings_query())
            .bind(conversation_id)
            .bind(&existing_regen_group_ids)
            .fetch_all(&mut *transaction)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation regen siblings"))?
            .into_iter()
            .filter_map(import_regen_sibling_from_pg)
            .collect::<Vec<_>>()
    };

    let plan = plan_chat_import_merge(&existing, &regen_siblings, imported);
    let stats = apply_chat_import_merge_plan(&mut transaction, conversation_id, &plan)
        .await
        .map_err(|_| ApiError::internal("Failed to merge chat import into conversation"))?;
    transaction
        .commit()
        .await
        .map_err(|_| ApiError::internal("Failed to commit chat import"))?;
    Ok(stats)
}

fn conversation_row_from_pg(row: sqlx::postgres::PgRow) -> ConversationRow {
    ConversationRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        updated_at: row.get("updated_at"),
        character_id: row.get("character_id"),
        title: row.get("title"),
        status: row.get("status"),
        user_profile_id: row.get("user_profile_id"),
        user_profile_name: row.get("user_profile_name"),
        last_message_content: row.get("last_message_content"),
        message_count: row.get("message_count"),
    }
}

fn message_row_from_pg(row: sqlx::postgres::PgRow) -> MessageRow {
    MessageRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        conversation_id: row.get("conversation_id"),
        parent_id: row.get("parent_id"),
        regen_group_id: row.get("regen_group_id"),
        role: row.get("role"),
        content: row.get("content"),
        is_active: row.get("is_active"),
        is_deleted: row.get("is_deleted"),
        thinking: row.get("thinking"),
        metadata: row.get("metadata"),
    }
}

fn media_row_from_pg(row: sqlx::postgres::PgRow) -> MessageMediaRow {
    MessageMediaRow {
        id: row.get("id"),
        message_id: row.get("message_id"),
        media_asset_id: row.get("media_asset_id"),
        mime_type: row.get("mime_type"),
        filename: row.get("filename"),
        display_order: row.get("display_order"),
    }
}

fn owned_message_row_from_pg(row: sqlx::postgres::PgRow) -> OwnedMessageRow {
    let character_id = row.get("character_id");
    OwnedMessageRow {
        message: message_row_from_pg(row),
        character_id,
    }
}

fn response_from_conversation_row(row: ConversationRow) -> Result<ConversationResponse, ApiError> {
    let user_profile_name = row
        .user_profile_name
        .filter(|name| !name.is_empty())
        .ok_or_else(|| ApiError::bad_request("Conversation is bound to an invalid user profile"))?;

    Ok(ConversationResponse {
        id: row.id,
        created_at: row.created_at,
        updated_at: row.updated_at,
        character_id: row.character_id,
        title: row.title,
        status: row.status,
        user_profile_id: row.user_profile_id,
        user_profile_name,
        last_message_content: row.last_message_content,
        message_count: row.message_count,
    })
}

fn response_from_message_row(
    row: MessageRow,
    media: Vec<MediaAttachmentResponse>,
) -> MessageResponse {
    MessageResponse {
        id: row.id,
        created_at: row.created_at,
        conversation_id: row.conversation_id,
        parent_id: row.parent_id,
        regen_group_id: row.regen_group_id,
        role: row.role,
        content: row.content,
        is_active: row.is_active,
        is_deleted: row.is_deleted,
        thinking: row.thinking,
        metadata: row.metadata,
        media,
    }
}

fn response_from_media_row(row: MessageMediaRow) -> MediaAttachmentResponse {
    MediaAttachmentResponse {
        id: row.id,
        media_asset_id: row.media_asset_id,
        mime_type: row.mime_type,
        filename: row.filename,
        display_order: row.display_order,
    }
}

fn profile_binding_from_pg(row: sqlx::postgres::PgRow) -> UserProfileBinding {
    UserProfileBinding { id: row.get("id") }
}

fn validate_title(title: &str) -> Result<(), ApiError> {
    if title.chars().count() > 200 {
        return Err(ApiError::unprocessable(
            "String should have at most 200 characters",
        ));
    }
    Ok(())
}

fn validate_status(status: &str) -> Result<(), ApiError> {
    if matches!(status, "active" | "archived") {
        Ok(())
    } else {
        Err(ApiError::unprocessable(
            "String should match pattern '^(active|archived)$'",
        ))
    }
}

fn conversation_create_fields(body: &ConversationCreateRequest) -> Vec<String> {
    let mut fields = vec!["character_id".to_string()];
    if !matches!(body.title, NullablePatchField::Missing) {
        fields.push("title".to_string());
    }
    if !matches!(body.user_profile_id, NullablePatchField::Missing) {
        fields.push("user_profile_id".to_string());
    }
    fields
}

fn conversation_update_fields(body: &ConversationUpdateRequest) -> Vec<String> {
    let mut fields = Vec::new();
    if !matches!(body.title, NullablePatchField::Missing) {
        fields.push("title".to_string());
    }
    if !matches!(body.status, NullablePatchField::Missing) {
        fields.push("status".to_string());
    }
    if !matches!(body.user_profile_id, NullablePatchField::Missing) {
        fields.push("user_profile_id".to_string());
    }
    fields
}

fn nullable_string_value(field: &NullablePatchField<String>) -> Option<String> {
    match field {
        NullablePatchField::Missing | NullablePatchField::Null => None,
        NullablePatchField::Value(value) => Some(value.clone()),
    }
}

fn nullable_uuid_value(field: &NullablePatchField<Uuid>) -> Option<Uuid> {
    match field {
        NullablePatchField::Missing | NullablePatchField::Null => None,
        NullablePatchField::Value(value) => Some(*value),
    }
}

async fn resolve_user_profile_for_conversation(
    pool: &PgPool,
    user_id: Uuid,
    requested_profile_id: Option<Uuid>,
) -> Result<UserProfileBinding, ApiError> {
    let row = if let Some(profile_id) = requested_profile_id {
        sqlx::query("SELECT id FROM user_profiles WHERE id = $1 AND user_id = $2 LIMIT 1")
            .bind(profile_id)
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to resolve user profile"))?
            .ok_or_else(|| ApiError::bad_request("Invalid user_profile_id"))?
    } else {
        sqlx::query(
            "SELECT id FROM user_profiles WHERE user_id = $1 \
             ORDER BY is_default DESC, created_at ASC LIMIT 1",
        )
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to resolve user profile"))?
        .ok_or_else(|| ApiError::bad_request("At least one user profile is required"))?
    };
    Ok(profile_binding_from_pg(row))
}

fn bounded_message_limit(limit: Option<i64>) -> i64 {
    limit.unwrap_or(50).clamp(1, 100)
}

fn parse_before_cursor(before: Option<&str>) -> Result<Option<DateTime<Utc>>, ApiError> {
    before
        .map(|value| {
            DateTime::parse_from_rfc3339(value)
                .map(|dt| dt.with_timezone(&Utc))
                .map_err(|_| ApiError::bad_request("Invalid cursor format"))
        })
        .transpose()
}

fn validate_message_edit_content(content: &str) -> Result<(), ApiError> {
    if content.is_empty() {
        return Err(ApiError::unprocessable(
            "String should have at least 1 character",
        ));
    }
    Ok(())
}

fn push_branch_parent_filter(builder: &mut QueryBuilder<'_, Postgres>, parent_id: Option<Uuid>) {
    if let Some(parent_id) = parent_id {
        builder.push(" AND parent_id = ").push_bind(parent_id);
    } else {
        builder.push(" AND parent_id IS NULL");
    }
}

pub async fn list_conversations(
    Query(query): Query<ConversationsQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<ConversationResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    let status_filter = query.status_filter.unwrap_or_else(|| "active".to_string());

    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(list_conversations_base_query());
    builder.push_bind(user.id);
    if let Some(character_id) = query.character_id {
        builder
            .push(" AND c.character_id = ")
            .push_bind(character_id);
    }
    if matches!(status_filter.as_str(), "active" | "archived") {
        builder.push(" AND c.status = ").push_bind(status_filter);
    }
    builder.push(" ORDER BY c.updated_at DESC");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list conversations"))?;

    rows.into_iter()
        .map(conversation_row_from_pg)
        .map(response_from_conversation_row)
        .collect::<Result<Vec<_>, _>>()
        .map(Json)
}

pub async fn get_conversation(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<ConversationResponse>, ApiError> {
    let pool = db_pool(&state)?;
    let detail_query = conversation_detail_query();
    let row = sqlx::query(&detail_query)
        .bind(conversation_id)
        .bind(user.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation"))?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    response_from_conversation_row(conversation_row_from_pg(row)).map(Json)
}

pub async fn create_conversation(
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<ConversationCreateRequest>,
) -> Result<(StatusCode, Json<ConversationResponse>), ApiError> {
    if let NullablePatchField::Value(title) = &body.title {
        validate_title(title)?;
    }
    preflight_conversation_create(&ConversationCreatePreflightRequest {
        user_id: user.id,
        create_fields: conversation_create_fields(&body),
    })
    .map_err(|err| ApiError::unprocessable(err.public_message()))?;

    let pool = db_pool(&state)?;
    let profile = resolve_user_profile_for_conversation(
        pool,
        user.id,
        nullable_uuid_value(&body.user_profile_id),
    )
    .await?;
    let row = sqlx::query(create_conversation_query())
        .bind(Uuid::new_v4())
        .bind(user.id)
        .bind(body.character_id)
        .bind(nullable_string_value(&body.title))
        .bind(profile.id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to create conversation"))?
        .ok_or_else(|| ApiError::not_found("Character not found"))?;

    response_from_conversation_row(conversation_row_from_pg(row))
        .map(|response| (StatusCode::CREATED, Json(response)))
}

pub async fn update_conversation(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<ConversationUpdateRequest>,
) -> Result<Json<ConversationResponse>, ApiError> {
    if let NullablePatchField::Value(title) = &body.title {
        validate_title(title)?;
    }
    if let NullablePatchField::Value(status) = &body.status {
        validate_status(status)?;
    }
    if matches!(body.user_profile_id, NullablePatchField::Null) {
        return Err(ApiError::bad_request("user_profile_id cannot be null"));
    }

    let pool = db_pool(&state)?;
    let update_fields = conversation_update_fields(&body);
    preflight_conversation_update(
        pool,
        &ConversationUpdatePreflightRequest {
            user_id: user.id,
            conversation_id,
            update_fields,
        },
    )
    .await
    .map_err(|err| match err {
        ConversationUpdatePreflightError::NotFound => ApiError::not_found("Conversation not found"),
        ConversationUpdatePreflightError::InvalidField(_) => {
            ApiError::unprocessable(err.public_message())
        }
        ConversationUpdatePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation update")
        }
    })?;

    let next_profile_id = match body.user_profile_id {
        NullablePatchField::Value(profile_id) => Some(
            resolve_user_profile_for_conversation(pool, user.id, Some(profile_id))
                .await?
                .id,
        ),
        NullablePatchField::Missing => None,
        NullablePatchField::Null => unreachable!("null user_profile_id rejected before DB"),
    };

    if matches!(
        (&body.title, &body.status, next_profile_id),
        (
            NullablePatchField::Missing,
            NullablePatchField::Missing,
            None
        )
    ) {
        let detail_query = conversation_detail_query();
        let row = sqlx::query(&detail_query)
            .bind(conversation_id)
            .bind(user.id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation"))?
            .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
        return response_from_conversation_row(conversation_row_from_pg(row)).map(Json);
    }

    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new("WITH updated AS ( UPDATE conversations SET ");
    let mut separated = builder.separated(", ");
    match &body.title {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            separated.push("title = NULL");
        }
        NullablePatchField::Value(title) => {
            separated.push("title = ").push_bind_unseparated(title);
        }
    }
    match &body.status {
        NullablePatchField::Missing => {}
        NullablePatchField::Null => {
            separated.push("status = NULL");
        }
        NullablePatchField::Value(status) => {
            separated.push("status = ").push_bind_unseparated(status);
        }
    }
    if let Some(profile_id) = next_profile_id {
        separated
            .push("user_profile_id = ")
            .push_bind_unseparated(profile_id);
    }
    separated.push("updated_at = NOW()");
    builder
        .push(" WHERE id = ")
        .push_bind(conversation_id)
        .push(" AND user_id = ")
        .push_bind(user.id)
        .push(update_conversation_returning_select_suffix());

    let row = builder
        .build()
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to update conversation"))?
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;

    response_from_conversation_row(conversation_row_from_pg(row)).map(Json)
}

async fn load_conversation_delete_inventory(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<(Uuid, Vec<Uuid>), ApiError> {
    let rows = sqlx::query(conversation_delete_inventory_query())
        .bind(conversation_id)
        .bind(user_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation delete inventory"))?;

    let first = rows
        .first()
        .ok_or_else(|| ApiError::not_found("Conversation not found"))?;
    let character_id: Uuid = first.get("character_id");
    let message_ids = rows
        .into_iter()
        .filter_map(|row| row.get::<Option<Uuid>, _>("message_id"))
        .collect::<Vec<_>>();

    Ok((character_id, message_ids))
}

async fn mark_memory_health_stale_after_conversation_delete(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    message_ids: &[Uuid],
) -> Result<(), sqlx::Error> {
    if message_ids.is_empty() {
        return Ok(());
    }

    let source_message_ids = message_ids.iter().map(Uuid::to_string).collect::<Vec<_>>();
    let change_patch = json!({
        "status": "stale",
        "reason": "message_deleted",
        "message_count": source_message_ids.len(),
    });
    let source_message_ids_json = json!(source_message_ids);

    for table_name in ["world_anchor", "mental_state", "chat_summaries"] {
        sqlx::query(memory_health_stale_insert_query())
            .bind(Uuid::new_v4())
            .bind(user_id)
            .bind(character_id)
            .bind(table_name)
            .bind(character_id)
            .bind(&change_patch)
            .bind(&source_message_ids_json)
            .execute(pool)
            .await?;
    }

    Ok(())
}

async fn delete_vectors_by_message_ids(
    pool: &PgPool,
    user_id: Uuid,
    message_ids: &[Uuid],
) -> Result<(), sqlx::Error> {
    if message_ids.is_empty() {
        return Ok(());
    }

    let source_message_ids = message_ids.iter().map(Uuid::to_string).collect::<Vec<_>>();
    sqlx::query(delete_vectors_by_message_ids_query())
        .bind(user_id)
        .bind(&source_message_ids)
        .execute(pool)
        .await?;
    Ok(())
}

async fn cleanup_table_memory_by_message_ids(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    message_ids: &[Uuid],
) -> Result<(), sqlx::Error> {
    if message_ids.is_empty() {
        return Ok(());
    }

    let source_message_ids = message_ids.iter().map(Uuid::to_string).collect::<Vec<_>>();
    for table_name in table_memory_cleanup_tables() {
        sqlx::query(&table_memory_delete_all_source_ids_query(table_name))
            .bind(user_id)
            .bind(character_id)
            .bind(&source_message_ids)
            .execute(pool)
            .await?;
        sqlx::query(&table_memory_remove_deleted_source_ids_query(table_name))
            .bind(user_id)
            .bind(character_id)
            .bind(&source_message_ids)
            .execute(pool)
            .await?;
    }

    Ok(())
}

pub(super) async fn best_effort_conversation_delete_cleanup(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
    message_ids: &[Uuid],
) {
    if message_ids.is_empty() {
        return;
    }

    if let Err(error) =
        mark_memory_health_stale_after_conversation_delete(pool, user_id, character_id, message_ids)
            .await
    {
        eprintln!("message cleanup failed to mark memory health stale: {error}");
    }
    if let Err(error) = delete_vectors_by_message_ids(pool, user_id, message_ids).await {
        eprintln!("message cleanup failed to delete vectors: {error}");
    }
    if let Err(error) =
        cleanup_table_memory_by_message_ids(pool, user_id, character_id, message_ids).await
    {
        eprintln!("message cleanup failed to update table memories: {error}");
    }
}

pub async fn delete_conversation(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    preflight_conversation_delete(
        pool,
        &ConversationDeletePreflightRequest {
            user_id: user.id,
            conversation_id,
        },
    )
    .await
    .map_err(|err| match err {
        ConversationDeletePreflightError::NotFound => ApiError::not_found("Conversation not found"),
        ConversationDeletePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation delete")
        }
    })?;

    let (character_id, message_ids) =
        load_conversation_delete_inventory(pool, conversation_id, user.id).await?;
    let deleted = sqlx::query(delete_conversation_query())
        .bind(conversation_id)
        .bind(user.id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete conversation"))?
        .rows_affected();

    if deleted == 0 {
        return Err(ApiError::not_found("Conversation not found"));
    }

    best_effort_conversation_delete_cleanup(pool, user.id, character_id, &message_ids).await;
    Ok(StatusCode::NO_CONTENT)
}

async fn ensure_conversation_owned(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<(), ApiError> {
    let exists: Option<Uuid> =
        sqlx::query_scalar("SELECT id FROM conversations WHERE id = $1 AND user_id = $2 LIMIT 1")
            .bind(conversation_id)
            .bind(user_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load conversation"))?;

    exists
        .map(|_| ())
        .ok_or_else(|| ApiError::not_found("Conversation not found"))
}

async fn load_message_media(
    pool: &PgPool,
    message_ids: &[Uuid],
) -> Result<HashMap<Uuid, Vec<MediaAttachmentResponse>>, ApiError> {
    if message_ids.is_empty() {
        return Ok(HashMap::new());
    }

    let rows = sqlx::query(
        "SELECT mm.id, mm.message_id, mm.media_asset_id, ma.mime_type, ma.filename, mm.display_order \
         FROM message_media mm \
         JOIN media_assets ma ON ma.id = mm.media_asset_id \
         WHERE mm.message_id = ANY($1) \
         ORDER BY mm.display_order",
    )
    .bind(message_ids)
    .fetch_all(pool)
    .await
    .map_err(|_| ApiError::internal("Failed to load message media"))?;

    let mut media_map: HashMap<Uuid, Vec<MediaAttachmentResponse>> = HashMap::new();
    for row in rows.into_iter().map(media_row_from_pg) {
        media_map
            .entry(row.message_id)
            .or_default()
            .push(response_from_media_row(row));
    }
    Ok(media_map)
}

async fn load_owned_message(
    pool: &PgPool,
    user_id: Uuid,
    message_id: Uuid,
) -> Result<OwnedMessageRow, ApiError> {
    sqlx::query(owned_message_base_query())
        .bind(message_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load message"))?
        .map(owned_message_row_from_pg)
        .ok_or_else(|| ApiError::not_found("Message not found"))
}

async fn enrich_message(pool: &PgPool, row: MessageRow) -> Result<MessageResponse, ApiError> {
    let mut media_map = load_message_media(pool, &[row.id]).await?;
    let media = media_map.remove(&row.id).unwrap_or_default();
    Ok(response_from_message_row(row, media))
}

fn map_branch_switch_preflight_error(err: ConversationBranchSwitchPreflightError) -> ApiError {
    match err {
        ConversationBranchSwitchPreflightError::NotFound => {
            ApiError::not_found("Message not found")
        }
        ConversationBranchSwitchPreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation branch switch")
        }
    }
}

fn map_message_edit_preflight_error(err: ConversationMessageEditPreflightError) -> ApiError {
    match err {
        ConversationMessageEditPreflightError::NotFound => ApiError::not_found("Message not found"),
        ConversationMessageEditPreflightError::InvalidField(_) => {
            ApiError::unprocessable("Invalid conversation message edit field")
        }
        ConversationMessageEditPreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation message edit")
        }
    }
}

fn map_message_delete_preflight_error(err: ConversationMessageDeletePreflightError) -> ApiError {
    match err {
        ConversationMessageDeletePreflightError::NotFound => {
            ApiError::not_found("Message not found")
        }
        ConversationMessageDeletePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation message delete")
        }
    }
}

fn map_message_batch_delete_preflight_error(
    err: ConversationMessageBatchDeletePreflightError,
) -> ApiError {
    match err {
        ConversationMessageBatchDeletePreflightError::NotFound => {
            ApiError::not_found("Message not found")
        }
        ConversationMessageBatchDeletePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation message batch delete")
        }
    }
}

fn map_message_send_preflight_error(err: ConversationMessageSendPreflightError) -> ApiError {
    match err {
        ConversationMessageSendPreflightError::ConversationNotFound => {
            ApiError::not_found("Conversation not found")
        }
        ConversationMessageSendPreflightError::MissingContentOrAttachment => {
            ApiError::bad_request("Either content, sticker_id, or media_asset_ids is required")
        }
        ConversationMessageSendPreflightError::ParentNotFound => {
            ApiError::bad_request("parent_id not found in this conversation")
        }
        ConversationMessageSendPreflightError::MediaAssetsNotFound => {
            ApiError::bad_request("Media assets not found")
        }
        ConversationMessageSendPreflightError::StickerNotFound => {
            ApiError::not_found("Sticker not found")
        }
        ConversationMessageSendPreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation message send")
        }
    }
}

fn map_message_regenerate_preflight_error(
    err: ConversationMessageRegeneratePreflightError,
) -> ApiError {
    match err {
        ConversationMessageRegeneratePreflightError::NotFound => {
            ApiError::not_found("Message not found")
        }
        ConversationMessageRegeneratePreflightError::InvalidRole => {
            ApiError::bad_request("Can only regenerate assistant messages")
        }
        ConversationMessageRegeneratePreflightError::MissingParentPointer => {
            ApiError::bad_request("Cannot regenerate: no parent message found")
        }
        ConversationMessageRegeneratePreflightError::MissingParentMessage => {
            ApiError::bad_request("Cannot regenerate: parent message not found")
        }
        ConversationMessageRegeneratePreflightError::Database(_) => {
            ApiError::internal("Failed to preflight conversation message regenerate")
        }
    }
}

fn validate_message_create_request(body: &MessageCreateRequest) -> Result<(), ApiError> {
    if body.content.as_deref().is_some_and(str::is_empty) {
        return Err(ApiError::unprocessable(
            "String should have at least 1 character",
        ));
    }
    Ok(())
}

fn message_create_has_content_or_attachment(body: &MessageCreateRequest) -> bool {
    body.content.is_some() || body.sticker_id.is_some() || !body.media_asset_ids.is_empty()
}

fn stream_context_from_pg(row: sqlx::postgres::PgRow) -> ConversationStreamContext {
    ConversationStreamContext {
        id: row.get("id"),
        character_id: row.get("character_id"),
        user_profile_id: row.get("user_profile_id"),
        memory_recall_enabled: row.get("memory_recall_enabled"),
        memory_recall_visible_in_chat: row.get("memory_recall_visible_in_chat"),
        memory_recall_config: row.get("memory_recall_config"),
        memory_write_enabled: row.get("memory_write_enabled"),
        memory_write_visible_in_chat: row.get("memory_write_visible_in_chat"),
        generation_temperature: row.get("generation_temperature"),
        generation_max_tokens: row.get("generation_max_tokens"),
        reasoning_effort: row.get("reasoning_effort"),
        enable_thinking: row.get("enable_thinking"),
    }
}

async fn load_conversation_stream_context(
    pool: &PgPool,
    conversation_id: Uuid,
    user_id: Uuid,
) -> Result<ConversationStreamContext, ApiError> {
    sqlx::query(conversation_stream_context_query())
        .bind(conversation_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation"))?
        .map(stream_context_from_pg)
        .ok_or_else(|| ApiError::not_found("Conversation not found"))
}

async fn resolve_sticker_attachment(
    pool: &PgPool,
    sticker_id: Option<Uuid>,
    user_id: Uuid,
) -> Result<Option<StickerAttachment>, ApiError> {
    let Some(sticker_id) = sticker_id else {
        return Ok(None);
    };
    let row = sqlx::query(sticker_attachment_query())
        .bind(sticker_id)
        .bind(user_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load sticker"))?
        .ok_or_else(|| ApiError::not_found("Sticker not found"))?;
    let tags: String = row.get("tags");
    Ok(Some(StickerAttachment {
        media_asset_id: row.get("media_asset_id"),
        metadata: json!({
            "sticker_id": sticker_id.to_string(),
            "sticker_tags": tags,
        }),
    }))
}

async fn attach_message_media(
    tx: &mut Transaction<'_, Postgres>,
    message_id: Uuid,
    media_asset_ids: impl IntoIterator<Item = Uuid>,
) -> Result<(), ApiError> {
    for (idx, media_asset_id) in media_asset_ids.into_iter().enumerate() {
        let display_order =
            i32::try_from(idx).map_err(|_| ApiError::bad_request("Too many media assets"))?;
        sqlx::query(message_media_insert_query())
            .bind(Uuid::new_v4())
            .bind(message_id)
            .bind(media_asset_id)
            .bind(display_order)
            .execute(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to attach message media"))?;
    }
    Ok(())
}

async fn insert_user_message_for_send(
    tx: &mut Transaction<'_, Postgres>,
    conversation_id: Uuid,
    body: &MessageCreateRequest,
    sticker: Option<&StickerAttachment>,
) -> Result<MessageRow, ApiError> {
    let metadata = sticker.map(|sticker| sticker.metadata.clone());
    let row = sqlx::query(message_send_insert_user_query())
        .bind(Uuid::new_v4())
        .bind(conversation_id)
        .bind(body.parent_id)
        .bind(&body.content)
        .bind(&metadata)
        .fetch_one(&mut **tx)
        .await
        .map_err(|_| ApiError::internal("Failed to create message"))?;
    let user_message = message_row_from_pg(row);

    let media_asset_ids = sticker
        .map(|sticker| sticker.media_asset_id)
        .into_iter()
        .chain(body.media_asset_ids.iter().copied())
        .collect::<Vec<_>>();
    attach_message_media(tx, user_message.id, media_asset_ids).await?;

    if let Some(parent_id) = body.parent_id {
        sqlx::query(message_send_deactivate_siblings_query())
            .bind(conversation_id)
            .bind(parent_id)
            .bind(user_message.id)
            .execute(&mut **tx)
            .await
            .map_err(|_| ApiError::internal("Failed to deactivate sibling messages"))?;
    }

    Ok(user_message)
}

async fn load_prompt_history(
    pool: &PgPool,
    conversation_id: Uuid,
) -> Result<Vec<MessagePromptRow>, ApiError> {
    let rows = sqlx::query(message_history_prompt_rows_query())
        .bind(conversation_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load conversation messages"))?;
    Ok(rows
        .into_iter()
        .map(|row| MessagePromptRow {
            role: row.get("role"),
            content: row.get("content"),
        })
        .collect())
}

async fn count_message_media(pool: &PgPool, message_id: Uuid) -> Result<i64, ApiError> {
    sqlx::query_scalar("SELECT COUNT(*)::BIGINT FROM chat_message_assets WHERE message_id = $1")
        .bind(message_id)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load message media count"))
}

async fn build_chat_generation_prompt(
    pool: &PgPool,
    context: &ConversationStreamContext,
    parent_message: &MessageRow,
    recall_context: Option<&str>,
) -> Result<String, ApiError> {
    let history = load_prompt_history(pool, context.id).await?;
    let mut lines = vec![
        "Continue the conversation as the assistant.".to_string(),
        "Preserve the established tone and respond to the latest user turn.".to_string(),
        String::new(),
    ];
    if let Some(recall_context) = recall_context
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        lines.push("[Related Memories]".to_string());
        lines.push(recall_context.to_string());
        lines.push(String::new());
    }
    lines.push("[Conversation]".to_string());
    for message in history {
        let content = message.content.trim();
        if content.is_empty() {
            continue;
        }
        lines.push(format!("[{}] {}", message.role, content));
    }

    let parent_content = parent_message.content.as_deref().unwrap_or("").trim();
    if parent_content.is_empty() {
        let media_count = count_message_media(pool, parent_message.id).await?;
        if media_count > 0 {
            lines.push("[latest_user_input] User sent media or a sticker attachment.".to_string());
        }
    }

    Ok(lines.join("\n").trim().to_string())
}

fn assistant_stream_frame(seq: &mut u64, event: &str, data: Value) -> String {
    *seq += 1;
    let (frame_type, value) = match event {
        "message_start" => ("f", json!({ "messageId": data["message_id"] })),
        "thinking_chunk" => ("g", data.get("content").cloned().unwrap_or(json!(""))),
        "content_chunk" => ("0", data.get("content").cloned().unwrap_or(json!(""))),
        "token_usage" => ("aui-data", json!({ "name": "token-usage", "data": data })),
        "memory_recall_progress" => ("aui-data", json!({ "name": "memory-recall", "data": data })),
        "memory_trigger" | "memory_update" => {
            ("aui-data", json!({ "name": "memory-write", "data": data }))
        }
        "prompt_inspect" => (
            "aui-data",
            json!({ "name": "prompt-inspect", "data": data }),
        ),
        "image_job" => ("aui-data", json!({ "name": "image-job", "data": data })),
        "table_edit_suggestion" => (
            "aui-data",
            json!({ "name": "table-edit-suggestion", "data": data }),
        ),
        "error" => (
            "3",
            data.get("error")
                .cloned()
                .unwrap_or(json!("Chat run failed")),
        ),
        "done" => ("d", data),
        unknown => (
            "3",
            json!(format!("Unsupported assistant stream event: {unknown}")),
        ),
    };
    let value = serde_json::to_string(&value)
        .expect("assistant stream values are JSON-serializable by construction");
    format!("{frame_type}:{value}\n")
}

fn assistant_stream_response(frames: String) -> Response {
    (
        [
            (header::CONTENT_TYPE, "text/plain; charset=utf-8"),
            (header::CACHE_CONTROL, "no-cache, no-transform"),
            (HeaderName::from_static("x-accel-buffering"), "no"),
            (HeaderName::from_static("x-vercel-ai-data-stream"), "v1"),
        ],
        frames,
    )
        .into_response()
}

fn token_usage_event_from_text_response(response: &crate::CandidateTextGenerateResponse) -> Value {
    json!({
        "provider": response.provider,
        "model": response.model,
        "prompt_tokens": response.prompt_tokens,
        "cache_write_prompt_tokens": response.cache_write_prompt_tokens,
        "cache_read_prompt_tokens": response.cache_read_prompt_tokens,
        "completion_tokens": response.completion_tokens,
        "total_tokens": response.total_tokens,
        "estimated_cost": response.estimated_cost,
    })
}

fn prompt_inspect_event(
    assistant_message_id: Uuid,
    prompt: &str,
    request: &CandidateTextGenerateRequest,
    generation: &crate::CandidateTextGenerateResponse,
) -> Value {
    let token_estimate = prompt.split_whitespace().count();
    json!({
        "message_id": assistant_message_id.to_string(),
        "model_info": {
            "provider": generation.provider,
            "model": generation.model,
            "base_url": null,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "reasoning_effort": request.reasoning_effort,
            "enable_thinking": request.enable_thinking,
            "token_estimate_mode": "rust_prompt_whitespace_estimate",
            "token_estimate_source": "blackbox-api-shell",
            "token_estimate_reason": "Rust public conversation SSE cutover uses candidate text generation with a conservative prompt estimate"
        },
        "sections": [{
            "key": "template_messages",
            "content": prompt,
            "char_count": prompt.chars().count(),
            "token_estimate": token_estimate,
            "message_count": 1
        }],
        "messages": [{
            "role": "user",
            "content": prompt,
            "token_estimate": token_estimate
        }],
        "total_token_estimate": token_estimate
    })
}

const RUST_PUBLIC_STRUCTURED_RECALL_UNAVAILABLE_REASON: &str =
    "rust_public_conversation_sse_structured_recall_runtime_unavailable";
const RUST_PUBLIC_RERANK_UNAVAILABLE_REASON: &str =
    "rust_public_conversation_sse_rerank_runtime_unavailable";
const RUST_PUBLIC_SUMMARY_UNAVAILABLE_REASON: &str =
    "rust_public_conversation_sse_summary_runtime_unavailable";

fn append_memory_recall_progress(
    frames: &mut String,
    seq: &mut u64,
    message_id: Uuid,
    step: &str,
    status: &str,
    detail: Value,
) {
    frames.push_str(&assistant_stream_frame(
        seq,
        "memory_recall_progress",
        json!({
            "message_id": message_id.to_string(),
            "step": step,
            "status": status,
            "detail": detail,
        }),
    ));
}

fn append_memory_trigger(
    frames: &mut String,
    seq: &mut u64,
    message_id: Uuid,
    loaded_tables: &[String],
    vector_hit_count: usize,
    chat_kept_count: usize,
    chunk_context_count: usize,
    recent_summary_count: usize,
    vector_status: &str,
    visible: bool,
) {
    if !visible {
        return;
    }

    frames.push_str(&assistant_stream_frame(
        seq,
        "memory_trigger",
        json!({
            "message_id": message_id.to_string(),
            "tables_loaded": !loaded_tables.is_empty(),
            "loaded_tables": loaded_tables,
            "vector_hit_count": vector_hit_count,
            "chat_kept_count": chat_kept_count,
            "chunk_context_count": chunk_context_count,
            "recent_summary_count": recent_summary_count,
            "vector_status": vector_status,
            "query_rewritten": false,
        }),
    ));
}

fn append_visible_memory_recall_progress(
    frames: &mut String,
    seq: &mut u64,
    message_id: Uuid,
    visible: bool,
    step: &str,
    status: &str,
    detail: Value,
) {
    if visible {
        append_memory_recall_progress(frames, seq, message_id, step, status, detail);
    }
}

fn structured_recall_table_visible(visibility: &HashMap<String, bool>, table_name: &str) -> bool {
    visibility.get(table_name).copied().unwrap_or(true)
}

fn non_null_json(value: Option<Value>) -> Option<Value> {
    value.filter(|inner| !inner.is_null())
}

async fn load_structured_recall_visibility(
    pool: &PgPool,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<HashMap<String, bool>, ApiError> {
    let rows = sqlx::query(structured_recall_visibility_query())
        .bind(user_id)
        .bind(character_id)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to load memory visibility config"))?;

    Ok(rows
        .into_iter()
        .map(|row| (row.get("table_name"), row.get("visible")))
        .collect())
}

async fn load_rust_public_structured_recall(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    query_vector: Option<&[f32]>,
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> Result<RustPublicStructuredRecallContext, ApiError> {
    let visibility = load_structured_recall_visibility(pool, user_id, context.character_id).await?;
    let mut recall_context = RustPublicStructuredRecallContext::default();

    if structured_recall_table_visible(&visibility, "world_anchor") {
        if let Some(row) = sqlx::query(memory_world_anchor_recall_query())
            .bind(user_id)
            .bind(context.character_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load world anchor memory"))?
        {
            recall_context.world_anchor = non_null_json(row.get("content"));
            recall_context.world_anchor_life_track = row.get("recent_life_track");
            if recall_context.world_anchor.is_some() {
                recall_context
                    .loaded_tables
                    .push("world_anchor".to_string());
            }
        }
    }

    if structured_recall_table_visible(&visibility, "mental_state") {
        if let Some(row) = sqlx::query(memory_mental_state_recall_query())
            .bind(user_id)
            .bind(context.character_id)
            .fetch_optional(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to load mental state memory"))?
        {
            recall_context.mental_state = non_null_json(row.get("content"));
            if recall_context.mental_state.is_some() {
                recall_context
                    .loaded_tables
                    .push("mental_state".to_string());
            }
        }
    }

    if let Some(query_vector) = query_vector {
        if structured_recall_table_visible(&visibility, "tasks") {
            recall_context.tasks =
                retrieve_structured_task_hits(pool, user_id, context, query_vector, recall_config)
                    .await?;
            if !recall_context.tasks.is_empty() {
                recall_context.loaded_tables.push("tasks".to_string());
            }
        }

        if structured_recall_table_visible(&visibility, "characters") {
            recall_context.characters = retrieve_structured_character_hits(
                pool,
                user_id,
                context,
                query_vector,
                recall_config,
            )
            .await?;
            if !recall_context.characters.is_empty() {
                recall_context.loaded_tables.push("characters".to_string());
            }
        }

        if structured_recall_table_visible(&visibility, "events") {
            recall_context.events =
                retrieve_structured_event_hits(pool, user_id, context, query_vector, recall_config)
                    .await?;
            if !recall_context.events.is_empty() {
                recall_context.loaded_tables.push("events".to_string());
            }
        }
    }

    Ok(recall_context)
}

fn structured_recall_candidate_counts(context: &RustPublicStructuredRecallContext) -> Value {
    json!({
        "world_anchor": usize::from(context.world_anchor.is_some()),
        "mental_state": usize::from(context.mental_state.is_some()),
        "characters": context.characters.len(),
        "events": context.events.len(),
        "tasks": context.tasks.len(),
    })
}

fn format_structured_recall_context(context: &RustPublicStructuredRecallContext) -> Option<String> {
    let mut sections = Vec::new();

    if let Some(world_anchor) = &context.world_anchor {
        let content = serde_json::to_string(world_anchor).unwrap_or_else(|_| "{}".to_string());
        sections.push(format!("[World Setting]\n{content}"));
    }
    if let Some(recent_life_track) = context
        .world_anchor_life_track
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        sections.push(format!("[Recent Life]\n{recent_life_track}"));
    }
    if let Some(mental_state) = &context.mental_state {
        let content = serde_json::to_string(mental_state).unwrap_or_else(|_| "{}".to_string());
        sections.push(format!("[Mental State]\n{content}"));
    }
    if !context.tasks.is_empty() {
        let lines = context
            .tasks
            .iter()
            .map(|task| format!("{} [{}]", task.title, task.status))
            .collect::<Vec<_>>();
        sections.push(format!("[Tasks]\n{}", lines.join("\n")));
    }
    if !context.characters.is_empty() {
        let lines = context
            .characters
            .iter()
            .map(|character| {
                let mut parts = vec![character.name.clone()];
                if let Some(relationship) = character
                    .relationship
                    .as_deref()
                    .map(str::trim)
                    .filter(|value| !value.is_empty())
                {
                    parts.push(format!("({relationship})"));
                }
                if let Some(recent_dynamics) = character
                    .recent_dynamics
                    .as_deref()
                    .map(str::trim)
                    .filter(|value| !value.is_empty())
                {
                    parts.push(format!("- {recent_dynamics}"));
                }
                parts.join(" ")
            })
            .collect::<Vec<_>>();
        sections.push(format!("[Known People]\n{}", lines.join("\n")));
    }
    if !context.events.is_empty() {
        let lines = context
            .events
            .iter()
            .map(|event| {
                let mut parts = vec![event.title.clone()];
                if let Some(event_date) = event.event_date {
                    parts.push(format!("({})", event_date.to_rfc3339()));
                }
                parts.join(" ")
            })
            .collect::<Vec<_>>();
        sections.push(format!("[Events]\n{}", lines.join("\n")));
    }

    (!sections.is_empty()).then(|| sections.join("\n\n"))
}

async fn append_structured_recall_progress_step(
    frames: &mut String,
    seq: &mut u64,
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    message_id: Uuid,
    visible: bool,
    query_vector: Option<&[f32]>,
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> (RustPublicStructuredRecallContext, bool) {
    match load_rust_public_structured_recall(pool, user_id, context, query_vector, recall_config)
        .await
    {
        Ok(structured_context) => {
            let status = if format_structured_recall_context(&structured_context).is_some() {
                "completed"
            } else {
                "skipped"
            };
            append_visible_memory_recall_progress(
                frames,
                seq,
                message_id,
                visible,
                "structured_retrieval",
                status,
                json!({
                    "loaded_tables": &structured_context.loaded_tables,
                    "candidate_counts": structured_recall_candidate_counts(&structured_context),
                    "retrieval_mode": if query_vector.is_some() {
                        "rust_public_original_query_vector"
                    } else {
                        "single_row_only_no_query_vector"
                    },
                    "query_rewritten": false,
                }),
            );
            (structured_context, false)
        }
        Err(_err) => {
            append_visible_memory_recall_progress(
                frames,
                seq,
                message_id,
                visible,
                "structured_retrieval",
                "error",
                json!({
                    "loaded_tables": [],
                    "candidate_counts": {},
                    "error": "structured_recall_failed",
                }),
            );
            (RustPublicStructuredRecallContext::default(), true)
        }
    }
}

fn format_chat_vector_recall_context(hits: &[ChatVectorRecallHit]) -> Option<String> {
    let lines = hits
        .iter()
        .map(|hit| hit.content.trim())
        .filter(|content| !content.is_empty())
        .map(|content| format!("- {content}"))
        .collect::<Vec<_>>();
    (!lines.is_empty()).then(|| lines.join("\n"))
}

fn format_chat_vector_recall_context_with_summaries(
    hits: &[ChatVectorRecallHit],
    summaries: &[ChunkContextSummaryHit],
) -> Option<String> {
    if summaries.is_empty() {
        return format_chat_vector_recall_context(hits);
    }

    let mut groups = Vec::new();
    for (chunk_index, hit) in hits.iter().enumerate() {
        let mut lines = Vec::new();
        for summary in summaries.iter().filter(|summary| {
            summary.chunk_index == chunk_index
                && summary.position == ChunkContextSummaryPosition::Before
        }) {
            if let Some(summary_text) = summary_text_line(summary) {
                lines.push(summary_text);
            }
        }
        let content = hit.content.trim();
        if !content.is_empty() {
            lines.push(format!("[Matched Chat] {content}"));
        }
        for summary in summaries.iter().filter(|summary| {
            summary.chunk_index == chunk_index
                && summary.position == ChunkContextSummaryPosition::After
        }) {
            if let Some(summary_text) = summary_text_line(summary) {
                lines.push(summary_text);
            }
        }
        if !lines.is_empty() {
            groups.push(lines.join("\n"));
        }
    }

    if groups.is_empty() {
        format_chat_vector_recall_context(hits)
    } else {
        Some(groups.join("\n\n"))
    }
}

fn summary_text_line(summary: &ChunkContextSummaryHit) -> Option<String> {
    let summary_text = summary.summary.trim();
    (!summary_text.is_empty()).then(|| format!("[Context Summary] {summary_text}"))
}

fn format_chat_summary_recall_context(hits: &[ChatSummaryRecallHit]) -> Option<String> {
    let lines = hits
        .iter()
        .map(|hit| hit.summary.trim())
        .filter(|summary| !summary.is_empty())
        .map(str::to_string)
        .collect::<Vec<_>>();
    (!lines.is_empty()).then(|| format!("[Chat History Summary]\n{}", lines.join("\n")))
}

fn chat_summary_turn_ranges(hits: &[ChatSummaryRecallHit]) -> Vec<Value> {
    hits.iter()
        .map(|hit| {
            json!({
                "conversation_id": hit.conversation_id.map(|id| id.to_string()),
                "turn_start": hit.turn_start,
                "turn_end": hit.turn_end,
            })
        })
        .collect()
}

fn chunk_context_turn_ranges(hits: &[ChunkContextSummaryHit]) -> Vec<Value> {
    hits.iter()
        .map(|hit| {
            json!({
                "chunk_index": hit.chunk_index,
                "position": match hit.position {
                    ChunkContextSummaryPosition::Before => "before",
                    ChunkContextSummaryPosition::After => "after",
                },
                "turn_start": hit.turn_start,
                "turn_end": hit.turn_end,
            })
        })
        .collect()
}

fn parse_source_message_ids(raw_ids: Option<Value>) -> Vec<Uuid> {
    match raw_ids {
        Some(Value::Array(values)) => values
            .into_iter()
            .filter_map(|value| match value {
                Value::String(raw_id) => Uuid::parse_str(&raw_id).ok(),
                _ => None,
            })
            .collect(),
        _ => Vec::new(),
    }
}

fn recent_summary_window_bounds(recall_config: &CharacterMemoryRecallConfigPayload) -> (i32, i32) {
    let skip_turns = recall_config.recent_summary_skip_turns.min(i32::MAX as u32) as i32;
    let load_turns = recall_config.recent_summary_load_turns.min(i32::MAX as u32) as i32;
    (skip_turns, skip_turns.saturating_sub(load_turns))
}

fn loaded_tables_with_recent_summaries(
    loaded_tables: &[String],
    recent_summary_count: usize,
) -> Vec<String> {
    let mut next = loaded_tables.to_vec();
    if recent_summary_count > 0 && !next.iter().any(|table| table == "chat_summaries") {
        next.push("chat_summaries".to_string());
    }
    next
}

fn combine_memory_recall_context(
    structured: Option<String>,
    chat: Option<String>,
    summary: Option<String>,
) -> Option<String> {
    let sections = [structured, chat, summary]
        .into_iter()
        .flatten()
        .map(|section| section.trim().to_string())
        .filter(|section| !section.is_empty())
        .collect::<Vec<_>>();
    (!sections.is_empty()).then(|| sections.join("\n\n"))
}

fn memory_recall_config_for_context(
    context: &ConversationStreamContext,
) -> Result<CharacterMemoryRecallConfigPayload, String> {
    build_character_response_memory_recall_payload(context.memory_recall_config.as_ref())
        .map_err(|err| err.to_string())
}

fn push_chat_vector_recall_query(
    builder: &mut QueryBuilder<'_, Postgres>,
    user_id: Uuid,
    context: &ConversationStreamContext,
    query_vector: &[f32],
    recall_config: &CharacterMemoryRecallConfigPayload,
) {
    builder
        .push_bind(user_id)
        .push(" AND character_id = ")
        .push_bind(context.character_id)
        .push(" AND source_type = ")
        .push_bind("chat".to_string())
        .push(" AND user_profile_id = ")
        .push_bind(context.user_profile_id);

    if recall_config.vector_max_distance < 1.0 {
        builder
            .push(" AND embedding <=> ")
            .push_bind(Vector::from(query_vector.to_vec()))
            .push(" <= ")
            .push_bind(recall_config.vector_max_distance);
    }

    builder
        .push(" ORDER BY embedding <=> ")
        .push_bind(Vector::from(query_vector.to_vec()))
        .push(" LIMIT ")
        .push_bind(i64::from(recall_config.chat_recall_k));
}

fn push_structured_vector_recall_query(
    builder: &mut QueryBuilder<'_, Postgres>,
    user_id: Uuid,
    context: &ConversationStreamContext,
    query_vector: &[f32],
    max_distance: f64,
    limit: u32,
) {
    builder
        .push_bind(user_id)
        .push(" AND character_id = ")
        .push_bind(context.character_id)
        .push(" AND embedding IS NOT NULL")
        .push(" AND embedding <=> ")
        .push_bind(Vector::from(query_vector.to_vec()))
        .push(" <= ")
        .push_bind(max_distance)
        .push(" ORDER BY embedding <=> ")
        .push_bind(Vector::from(query_vector.to_vec()))
        .push(" LIMIT ")
        .push_bind(i64::from(limit));
}

async fn retrieve_structured_task_hits(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    query_vector: &[f32],
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> Result<Vec<RustPublicStructuredTask>, ApiError> {
    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(memory_tasks_vector_recall_base_query());
    push_structured_vector_recall_query(
        &mut builder,
        user_id,
        context,
        query_vector,
        recall_config.vector_max_distance,
        recall_config.tasks_recall_k,
    );

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to retrieve task memory vectors"))?;

    Ok(rows
        .into_iter()
        .map(|row| RustPublicStructuredTask {
            title: row.get("title"),
            status: row.get("status"),
        })
        .collect())
}

async fn retrieve_structured_character_hits(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    query_vector: &[f32],
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> Result<Vec<RustPublicStructuredCharacter>, ApiError> {
    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(memory_characters_vector_recall_base_query());
    push_structured_vector_recall_query(
        &mut builder,
        user_id,
        context,
        query_vector,
        recall_config.vector_max_distance,
        recall_config.characters_recall_k,
    );

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to retrieve character memory vectors"))?;

    Ok(rows
        .into_iter()
        .map(|row| RustPublicStructuredCharacter {
            name: row.get("name"),
            relationship: row.get("relationship"),
            recent_dynamics: row.get("recent_dynamics"),
        })
        .collect())
}

async fn retrieve_structured_event_hits(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    query_vector: &[f32],
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> Result<Vec<RustPublicStructuredEvent>, ApiError> {
    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(memory_events_vector_recall_base_query());
    push_structured_vector_recall_query(
        &mut builder,
        user_id,
        context,
        query_vector,
        recall_config.vector_max_distance,
        recall_config.events_recall_k,
    );

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to retrieve event memory vectors"))?;

    Ok(rows
        .into_iter()
        .map(|row| RustPublicStructuredEvent {
            title: row.get("title"),
            event_date: row.get("event_date"),
        })
        .collect())
}

async fn retrieve_chat_vector_hits(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    query_vector: &[f32],
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> Result<Vec<ChatVectorRecallHit>, ApiError> {
    let mut builder: QueryBuilder<'_, Postgres> =
        QueryBuilder::new(chat_vector_recall_base_query());
    push_chat_vector_recall_query(&mut builder, user_id, context, query_vector, recall_config);

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to retrieve chat memory vectors"))?;

    Ok(rows
        .into_iter()
        .map(|row| ChatVectorRecallHit {
            content: row.get("content"),
            source_message_ids: parse_source_message_ids(row.get("source_message_ids")),
        })
        .collect())
}

async fn retrieve_recent_chat_summaries(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> Result<Vec<ChatSummaryRecallHit>, ApiError> {
    let (skip_turns, lower_bound) = recent_summary_window_bounds(recall_config);

    let rows = sqlx::query(recent_chat_summaries_recall_query())
        .bind(user_id)
        .bind(context.character_id)
        .bind(context.id)
        .bind(skip_turns)
        .bind(lower_bound)
        .bind(i64::from(recall_config.recent_summary_keep_k))
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to retrieve recent chat summaries"))?;

    Ok(rows
        .into_iter()
        .map(|row| ChatSummaryRecallHit {
            conversation_id: row.get("conversation_id"),
            summary: row.get("summary"),
            turn_start: row.get("turn_start"),
            turn_end: row.get("turn_end"),
        })
        .collect())
}

fn chat_summary_row_from_pg(row: sqlx::postgres::PgRow) -> ChatSummaryRecallRow {
    ChatSummaryRecallRow {
        id: row.get("id"),
        conversation_id: row.get("conversation_id"),
        summary: row.get("summary"),
        turn_start: row.get("turn_start"),
        turn_end: row.get("turn_end"),
    }
}

async fn load_chunk_context_summary(
    pool: &PgPool,
    query: &str,
    user_id: Uuid,
    context: &ConversationStreamContext,
    conversation_id: Uuid,
    boundary_turn: i32,
) -> Result<Option<ChatSummaryRecallRow>, ApiError> {
    let row = sqlx::query(query)
        .bind(user_id)
        .bind(context.character_id)
        .bind(conversation_id)
        .bind(boundary_turn)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to retrieve chunk context summary"))?;

    Ok(row.map(chat_summary_row_from_pg))
}

fn chunk_turn_range_counts(before_count: i64, through_count: i64) -> (i32, i32) {
    let turn_start = before_count.saturating_div(2).saturating_add(1);
    let through_turn = through_count.saturating_add(1).saturating_div(2);
    let turn_end = turn_start.max(through_turn);
    (
        turn_start.min(i64::from(i32::MAX)) as i32,
        turn_end.min(i64::from(i32::MAX)) as i32,
    )
}

async fn load_message_turn_range_for_chunk(
    pool: &PgPool,
    conversation_id: Uuid,
    earliest: DateTime<Utc>,
    latest: DateTime<Utc>,
) -> Result<(i32, i32), ApiError> {
    let row = sqlx::query(message_turn_counts_for_chunk_query())
        .bind(conversation_id)
        .bind(earliest)
        .bind(latest)
        .fetch_one(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to calculate chunk message turn range"))?;
    Ok(chunk_turn_range_counts(
        row.get("before_count"),
        row.get("through_count"),
    ))
}

async fn retrieve_chunk_context_summaries(
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    hits: &[ChatVectorRecallHit],
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> Result<Vec<ChunkContextSummaryHit>, ApiError> {
    if hits.is_empty()
        || !recall_config.chunk_context_enabled
        || recall_config.chunk_context_keep_k == 0
    {
        return Ok(Vec::new());
    }

    let mut source_message_ids = Vec::new();
    let mut seen_message_ids = HashSet::new();
    for hit in hits {
        for message_id in &hit.source_message_ids {
            if seen_message_ids.insert(*message_id) {
                source_message_ids.push(message_id.to_string());
            }
        }
    }
    if source_message_ids.is_empty() {
        return Ok(Vec::new());
    }

    let message_rows = sqlx::query(source_messages_for_chunk_context_query())
        .bind(&source_message_ids)
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to retrieve chunk source messages"))?;
    let source_messages = message_rows
        .into_iter()
        .map(|row| {
            (
                row.get::<Uuid, _>("id"),
                SourceMessageTurnRow {
                    conversation_id: row.get("conversation_id"),
                    created_at: row.get("created_at"),
                },
            )
        })
        .collect::<HashMap<_, _>>();
    if source_messages.is_empty() {
        return Ok(Vec::new());
    }

    let mut summaries = Vec::new();
    let mut seen_summary_ids = HashSet::new();
    let keep_limit = recall_config.chunk_context_keep_k as usize;

    for (chunk_index, hit) in hits.iter().enumerate() {
        let rows = hit
            .source_message_ids
            .iter()
            .filter_map(|message_id| source_messages.get(message_id))
            .collect::<Vec<_>>();
        let Some(first_row) = rows.first() else {
            continue;
        };
        let conversation_id = first_row.conversation_id;
        let timestamps = rows
            .iter()
            .filter(|row| row.conversation_id == conversation_id)
            .map(|row| row.created_at)
            .collect::<Vec<_>>();
        if timestamps.is_empty() {
            continue;
        }
        let earliest = timestamps
            .iter()
            .min()
            .copied()
            .expect("non-empty timestamp list");
        let latest = timestamps
            .iter()
            .max()
            .copied()
            .expect("non-empty timestamp list");
        let (turn_start, turn_end) =
            load_message_turn_range_for_chunk(pool, conversation_id, earliest, latest).await?;

        for (position, summary) in [
            (
                ChunkContextSummaryPosition::Before,
                load_chunk_context_summary(
                    pool,
                    previous_chat_summary_for_chunk_query(),
                    user_id,
                    context,
                    conversation_id,
                    turn_start,
                )
                .await?,
            ),
            (
                ChunkContextSummaryPosition::After,
                load_chunk_context_summary(
                    pool,
                    next_chat_summary_for_chunk_query(),
                    user_id,
                    context,
                    conversation_id,
                    turn_end,
                )
                .await?,
            ),
        ] {
            let Some(summary) = summary else {
                continue;
            };
            if !seen_summary_ids.insert(summary.id) {
                continue;
            }
            summaries.push(ChunkContextSummaryHit {
                conversation_id: summary.conversation_id,
                summary: summary.summary,
                position,
                chunk_index,
                turn_start: summary.turn_start,
                turn_end: summary.turn_end,
            });
            if summaries.len() >= keep_limit {
                return Ok(summaries);
            }
        }
    }

    Ok(summaries)
}

async fn run_rust_public_chat_vector_recall(
    frames: &mut String,
    seq: &mut u64,
    pool: &PgPool,
    service: &dyn CandidateWritePort,
    user_id: Uuid,
    context: &ConversationStreamContext,
    parent_message: &MessageRow,
    assistant_message_id: Uuid,
    visible: bool,
) -> RustPublicMemoryRecallOutcome {
    let user_text = parent_message.content.as_deref().unwrap_or("").trim();

    append_visible_memory_recall_progress(
        frames,
        seq,
        assistant_message_id,
        visible,
        "query_rewrite",
        "completed",
        json!({
            "queries_count": usize::from(!user_text.is_empty()),
            "mode": "rust_public_original_query",
        }),
    );

    let recall_config = match memory_recall_config_for_context(context) {
        Ok(config) => config,
        Err(error) => {
            append_visible_memory_recall_progress(
                frames,
                seq,
                assistant_message_id,
                visible,
                "embedding",
                "skipped",
                json!({
                    "vector_status": "error",
                    "vector_dim": 0,
                    "error": error,
                }),
            );
            append_structured_recall_unavailable_step(frames, seq, assistant_message_id, visible);
            append_recall_tail_after_structured(
                frames,
                seq,
                pool,
                user_id,
                context,
                assistant_message_id,
                visible,
                &[],
                "error",
                0,
                0,
                true,
            )
            .await;
            return RustPublicMemoryRecallOutcome {
                prompt_context: None,
            };
        }
    };

    if user_text.is_empty() {
        append_visible_memory_recall_progress(
            frames,
            seq,
            assistant_message_id,
            visible,
            "embedding",
            "skipped",
            json!({
                "vector_status": "empty_query",
                "vector_dim": 0,
            }),
        );
        let (structured_context, structured_had_error) = append_structured_recall_progress_step(
            frames,
            seq,
            pool,
            user_id,
            context,
            assistant_message_id,
            visible,
            None,
            &recall_config,
        )
        .await;
        let summary_context = append_recall_tail_after_structured(
            frames,
            seq,
            pool,
            user_id,
            context,
            assistant_message_id,
            visible,
            &structured_context.loaded_tables,
            "empty_query",
            0,
            0,
            structured_had_error,
        )
        .await;
        return RustPublicMemoryRecallOutcome {
            prompt_context: combine_memory_recall_context(
                format_structured_recall_context(&structured_context),
                None,
                summary_context,
            ),
        };
    }

    let embedding = match service
        .embed_memory_writeback_texts(&CandidateMemoryWritebackEmbedRequest {
            user_id,
            character_id: context.character_id,
            conversation_id: context.id,
            texts: vec![user_text.to_string()],
        })
        .await
    {
        Ok(response) => {
            let vector = response.vectors.first().cloned().unwrap_or_default();
            append_visible_memory_recall_progress(
                frames,
                seq,
                assistant_message_id,
                visible,
                "embedding",
                if vector.is_empty() {
                    "error"
                } else {
                    "completed"
                },
                json!({
                    "vector_status": if vector.is_empty() { "error" } else { "ready" },
                    "vector_dim": vector.len(),
                    "provider": response.provider,
                    "model": response.model,
                }),
            );
            if vector.is_empty() {
                let (structured_context, _structured_had_error) =
                    append_structured_recall_progress_step(
                        frames,
                        seq,
                        pool,
                        user_id,
                        context,
                        assistant_message_id,
                        visible,
                        None,
                        &recall_config,
                    )
                    .await;
                let summary_context = append_recall_tail_after_structured(
                    frames,
                    seq,
                    pool,
                    user_id,
                    context,
                    assistant_message_id,
                    visible,
                    &structured_context.loaded_tables,
                    "error",
                    0,
                    0,
                    true,
                )
                .await;
                return RustPublicMemoryRecallOutcome {
                    prompt_context: combine_memory_recall_context(
                        format_structured_recall_context(&structured_context),
                        None,
                        summary_context,
                    ),
                };
            }
            vector
        }
        Err(err) => {
            append_visible_memory_recall_progress(
                frames,
                seq,
                assistant_message_id,
                visible,
                "embedding",
                "error",
                json!({
                    "vector_status": "error",
                    "vector_dim": 0,
                    "error": err.to_string(),
                }),
            );
            let (structured_context, _structured_had_error) =
                append_structured_recall_progress_step(
                    frames,
                    seq,
                    pool,
                    user_id,
                    context,
                    assistant_message_id,
                    visible,
                    None,
                    &recall_config,
                )
                .await;
            let summary_context = append_recall_tail_after_structured(
                frames,
                seq,
                pool,
                user_id,
                context,
                assistant_message_id,
                visible,
                &structured_context.loaded_tables,
                "error",
                0,
                0,
                true,
            )
            .await;
            return RustPublicMemoryRecallOutcome {
                prompt_context: combine_memory_recall_context(
                    format_structured_recall_context(&structured_context),
                    None,
                    summary_context,
                ),
            };
        }
    };

    let (structured_context, structured_had_error) = append_structured_recall_progress_step(
        frames,
        seq,
        pool,
        user_id,
        context,
        assistant_message_id,
        visible,
        Some(&embedding),
        &recall_config,
    )
    .await;

    let (retrieved_hits, vector_status, vector_had_error) =
        match retrieve_chat_vector_hits(pool, user_id, context, &embedding, &recall_config).await {
            Ok(hits) => {
                let status = if hits.is_empty() {
                    "skipped"
                } else {
                    "completed"
                };
                append_visible_memory_recall_progress(
                    frames,
                    seq,
                    assistant_message_id,
                    visible,
                    "vector_retrieval",
                    status,
                    json!({
                        "retrieved_count": hits.len(),
                        "vector_status": "ready",
                    }),
                );
                (hits, "ready".to_string(), false)
            }
            Err(_err) => {
                append_visible_memory_recall_progress(
                    frames,
                    seq,
                    assistant_message_id,
                    visible,
                    "vector_retrieval",
                    "error",
                    json!({
                        "retrieved_count": 0,
                        "vector_status": "error",
                        "error": "chat_vector_retrieval_failed",
                    }),
                );
                (Vec::new(), "error".to_string(), true)
            }
        };

    let vector_hit_count = retrieved_hits.len();
    append_visible_memory_recall_progress(
        frames,
        seq,
        assistant_message_id,
        visible,
        "structured_rerank",
        "skipped",
        json!({
            "candidate_counts": {},
            "kept_counts": {},
            "total_kept": 0,
            "reason": RUST_PUBLIC_RERANK_UNAVAILABLE_REASON,
        }),
    );

    let chat_kept_count = retrieved_hits.len().min(recall_config.chat_keep_k as usize);
    append_visible_memory_recall_progress(
        frames,
        seq,
        assistant_message_id,
        visible,
        "chat_rerank",
        "skipped",
        json!({
            "candidate_count": retrieved_hits.len(),
            "kept_count": chat_kept_count,
            "reason": RUST_PUBLIC_RERANK_UNAVAILABLE_REASON,
        }),
    );
    let kept_hits = retrieved_hits
        .iter()
        .take(chat_kept_count)
        .cloned()
        .collect::<Vec<_>>();
    let (chunk_context_summaries, chunk_context_had_error) = append_chunk_context_progress_step(
        frames,
        seq,
        pool,
        user_id,
        context,
        assistant_message_id,
        visible,
        &kept_hits,
        &recall_config,
    )
    .await;
    let (recent_summary_hits, recent_summary_had_error) = append_recent_summary_progress_step(
        frames,
        seq,
        pool,
        user_id,
        context,
        assistant_message_id,
        visible,
        &recall_config,
    )
    .await;
    let loaded_tables = loaded_tables_with_recent_summaries(
        &structured_context.loaded_tables,
        recent_summary_hits.len(),
    );
    append_memory_trigger(
        frames,
        seq,
        assistant_message_id,
        &loaded_tables,
        vector_hit_count,
        chat_kept_count,
        chunk_context_summaries.len(),
        recent_summary_hits.len(),
        &vector_status,
        visible,
    );
    append_visible_memory_recall_progress(
        frames,
        seq,
        assistant_message_id,
        visible,
        "done",
        if vector_had_error
            || structured_had_error
            || chunk_context_had_error
            || recent_summary_had_error
        {
            "error"
        } else {
            "completed"
        },
        json!({
            "total_tables": loaded_tables.len(),
            "total_vectors": vector_hit_count,
            "chat_kept_count": chat_kept_count,
        }),
    );

    RustPublicMemoryRecallOutcome {
        prompt_context: combine_memory_recall_context(
            format_structured_recall_context(&structured_context),
            format_chat_vector_recall_context_with_summaries(&kept_hits, &chunk_context_summaries),
            format_chat_summary_recall_context(&recent_summary_hits),
        ),
    }
}

fn append_structured_recall_unavailable_step(
    frames: &mut String,
    seq: &mut u64,
    message_id: Uuid,
    visible: bool,
) {
    append_visible_memory_recall_progress(
        frames,
        seq,
        message_id,
        visible,
        "structured_retrieval",
        "skipped",
        json!({
            "loaded_tables": [],
            "candidate_counts": {},
            "reason": RUST_PUBLIC_STRUCTURED_RECALL_UNAVAILABLE_REASON,
        }),
    );
}

fn append_chunk_context_unavailable_progress(
    frames: &mut String,
    seq: &mut u64,
    message_id: Uuid,
    visible: bool,
) {
    append_visible_memory_recall_progress(
        frames,
        seq,
        message_id,
        visible,
        "chunk_context",
        "skipped",
        json!({
            "summary_count": 0,
            "reason": RUST_PUBLIC_SUMMARY_UNAVAILABLE_REASON,
        }),
    );
}

async fn append_chunk_context_progress_step(
    frames: &mut String,
    seq: &mut u64,
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    message_id: Uuid,
    visible: bool,
    hits: &[ChatVectorRecallHit],
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> (Vec<ChunkContextSummaryHit>, bool) {
    if !recall_config.chunk_context_enabled {
        append_visible_memory_recall_progress(
            frames,
            seq,
            message_id,
            visible,
            "chunk_context",
            "skipped",
            json!({
                "summary_count": 0,
                "reason": "chunk_context_disabled",
            }),
        );
        return (Vec::new(), false);
    }

    match retrieve_chunk_context_summaries(pool, user_id, context, hits, recall_config).await {
        Ok(summaries) => {
            append_visible_memory_recall_progress(
                frames,
                seq,
                message_id,
                visible,
                "chunk_context",
                if summaries.is_empty() {
                    "skipped"
                } else {
                    "completed"
                },
                json!({
                    "summary_count": summaries.len(),
                    "turn_ranges": chunk_context_turn_ranges(&summaries),
                }),
            );
            (summaries, false)
        }
        Err(_err) => {
            append_visible_memory_recall_progress(
                frames,
                seq,
                message_id,
                visible,
                "chunk_context",
                "error",
                json!({
                    "summary_count": 0,
                    "error": "chunk_context_summary_retrieval_failed",
                }),
            );
            (Vec::new(), true)
        }
    }
}

async fn append_recent_summary_progress_step(
    frames: &mut String,
    seq: &mut u64,
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    message_id: Uuid,
    visible: bool,
    recall_config: &CharacterMemoryRecallConfigPayload,
) -> (Vec<ChatSummaryRecallHit>, bool) {
    let (skip_turns, lower_bound) = recent_summary_window_bounds(recall_config);
    match retrieve_recent_chat_summaries(pool, user_id, context, recall_config).await {
        Ok(hits) => {
            append_visible_memory_recall_progress(
                frames,
                seq,
                message_id,
                visible,
                "recent_summary",
                if hits.is_empty() {
                    "skipped"
                } else {
                    "completed"
                },
                json!({
                    "summary_count": hits.len(),
                    "turn_ranges": chat_summary_turn_ranges(&hits),
                    "window": {
                        "skip_turns": skip_turns,
                        "lower_bound": lower_bound,
                        "keep_k": recall_config.recent_summary_keep_k,
                    },
                    "window_mode": "rust_public_config_window",
                }),
            );
            (hits, false)
        }
        Err(_err) => {
            append_visible_memory_recall_progress(
                frames,
                seq,
                message_id,
                visible,
                "recent_summary",
                "error",
                json!({
                    "summary_count": 0,
                    "error": "recent_summary_retrieval_failed",
                    "window": {
                        "skip_turns": skip_turns,
                        "lower_bound": lower_bound,
                        "keep_k": recall_config.recent_summary_keep_k,
                    },
                    "window_mode": "rust_public_config_window",
                }),
            );
            (Vec::new(), true)
        }
    }
}

async fn append_recall_tail_after_structured(
    frames: &mut String,
    seq: &mut u64,
    pool: &PgPool,
    user_id: Uuid,
    context: &ConversationStreamContext,
    message_id: Uuid,
    visible: bool,
    loaded_tables: &[String],
    vector_status: &str,
    vector_hit_count: usize,
    chat_kept_count: usize,
    had_error: bool,
) -> Option<String> {
    append_visible_memory_recall_progress(
        frames,
        seq,
        message_id,
        visible,
        "vector_retrieval",
        "skipped",
        json!({
            "retrieved_count": vector_hit_count,
            "vector_status": vector_status,
        }),
    );
    append_visible_memory_recall_progress(
        frames,
        seq,
        message_id,
        visible,
        "structured_rerank",
        "skipped",
        json!({
            "candidate_counts": {},
            "kept_counts": {},
            "total_kept": 0,
            "reason": RUST_PUBLIC_RERANK_UNAVAILABLE_REASON,
        }),
    );
    append_visible_memory_recall_progress(
        frames,
        seq,
        message_id,
        visible,
        "chat_rerank",
        "skipped",
        json!({
            "candidate_count": vector_hit_count,
            "kept_count": chat_kept_count,
            "reason": RUST_PUBLIC_RERANK_UNAVAILABLE_REASON,
        }),
    );
    append_chunk_context_unavailable_progress(frames, seq, message_id, visible);
    let (recent_summary_hits, recent_summary_had_error) =
        match memory_recall_config_for_context(context) {
            Ok(recall_config) => {
                append_recent_summary_progress_step(
                    frames,
                    seq,
                    pool,
                    user_id,
                    context,
                    message_id,
                    visible,
                    &recall_config,
                )
                .await
            }
            Err(error) => {
                append_visible_memory_recall_progress(
                    frames,
                    seq,
                    message_id,
                    visible,
                    "recent_summary",
                    "error",
                    json!({
                        "summary_count": 0,
                        "error": error,
                    }),
                );
                (Vec::new(), true)
            }
        };
    let loaded_tables =
        loaded_tables_with_recent_summaries(loaded_tables, recent_summary_hits.len());
    append_memory_trigger(
        frames,
        seq,
        message_id,
        &loaded_tables,
        vector_hit_count,
        chat_kept_count,
        0,
        recent_summary_hits.len(),
        vector_status,
        visible,
    );
    append_visible_memory_recall_progress(
        frames,
        seq,
        message_id,
        visible,
        "done",
        if had_error || recent_summary_had_error {
            "error"
        } else {
            "completed"
        },
        json!({
            "total_tables": loaded_tables.len(),
            "total_vectors": vector_hit_count,
            "chat_kept_count": chat_kept_count,
        }),
    );
    format_chat_summary_recall_context(&recent_summary_hits)
}

async fn materialize_chat_sse_response(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    context: ConversationStreamContext,
    parent_message: MessageRow,
    regen_group_id: Option<Uuid>,
    assistant_message_id: Option<Uuid>,
) -> Result<Response, ApiError> {
    let mut seq = 0_u64;
    let mut frames = String::new();
    let mut finish_reason = "stop";
    let mut usage = json!({ "inputTokens": 0, "outputTokens": 0 });

    let service = state
        .candidate_write
        .as_ref()
        .ok_or_else(|| ApiError::internal("candidate write service is not configured"))?;
    let start = service
        .create_message_start(&crate::CandidateMessageStartRequest {
            conversation_id: context.id,
            parent_id: parent_message.id,
            regen_group_id,
            message_id: assistant_message_id,
        })
        .await
        .map_err(map_candidate_message_start_error)?;
    let assistant = MessageRow {
        id: start.message_id,
        created_at: Utc::now(),
        conversation_id: start.conversation_id,
        parent_id: Some(parent_message.id),
        regen_group_id: start.regen_group_id,
        role: "assistant".to_string(),
        content: Some(String::new()),
        is_active: true,
        is_deleted: false,
        thinking: None,
        metadata: None,
    };

    let mut start_data = json!({
        "message_id": assistant.id.to_string(),
        "conversation_id": context.id.to_string(),
        "role": "assistant",
    });
    if let Some(regen_group_id) = regen_group_id {
        start_data["regen_group_id"] = json!(regen_group_id.to_string());
    }
    frames.push_str(&assistant_stream_frame(
        &mut seq,
        "message_start",
        start_data,
    ));

    let recall_outcome = if context.memory_recall_enabled {
        Some(
            run_rust_public_chat_vector_recall(
                &mut frames,
                &mut seq,
                pool,
                service.as_ref(),
                user_id,
                &context,
                &parent_message,
                assistant.id,
                context.memory_recall_visible_in_chat,
            )
            .await,
        )
    } else {
        None
    };

    let prompt = build_chat_generation_prompt(
        pool,
        &context,
        &parent_message,
        recall_outcome
            .as_ref()
            .and_then(|outcome| outcome.prompt_context.as_deref()),
    )
    .await?;
    let prompt = if prompt.trim().is_empty() {
        "Continue the conversation as the assistant.".to_string()
    } else {
        prompt
    };
    let max_tokens = u32::try_from(context.generation_max_tokens)
        .map_err(|_| ApiError::internal("Chat scheme max_tokens is invalid"))?;
    let generation_request = CandidateTextGenerateRequest {
        user_id,
        conversation_id: Some(context.id),
        task_type: "main_chat".to_string(),
        prompt: prompt.clone(),
        max_tokens,
        temperature: context.generation_temperature,
        reasoning_effort: context.reasoning_effort.clone(),
        enable_thinking: context.enable_thinking,
    };

    match service.generate_text(&generation_request).await {
        Ok(generation) => {
            frames.push_str(&assistant_stream_frame(
                &mut seq,
                "prompt_inspect",
                prompt_inspect_event(assistant.id, &prompt, &generation_request, &generation),
            ));

            service
                .persist_chat_message_content(&CandidateMessageContentRequest {
                    assistant_message_id: assistant.id,
                    final_content: generation.content.clone(),
                    thinking: None,
                    metadata: Some(json!({
                        "prompt_inspect": {
                            "total_token_estimate": prompt.split_whitespace().count(),
                            "model_info": {
                                "provider": generation.provider,
                                "model": generation.model,
                                "base_url": null,
                                "temperature": generation_request.temperature,
                                "max_tokens": generation_request.max_tokens,
                                "reasoning_effort": generation_request.reasoning_effort,
                                "enable_thinking": generation_request.enable_thinking,
                            },
                        },
                    })),
                    finalize: true,
                })
                .await
                .map_err(|err| {
                    ApiError::internal(format!("Failed to persist assistant message: {err}"))
                })?;

            if !generation.content.is_empty() {
                frames.push_str(&assistant_stream_frame(
                    &mut seq,
                    "content_chunk",
                    json!({
                        "message_id": assistant.id.to_string(),
                        "content": generation.content,
                    }),
                ));
            }

            if context.memory_write_enabled && !generation.content.trim().is_empty() {
                let command = MemoryWritebackCommand {
                    user_id,
                    character_id: context.character_id,
                    conversation_id: context.id,
                    user_profile_id: Some(context.user_profile_id),
                    message_ids: vec![parent_message.id, assistant.id],
                };
                if let Ok(status) = service
                    .enqueue_memory_writeback(&command, assistant.id)
                    .await
                    && context.memory_write_visible_in_chat
                {
                    frames.push_str(&assistant_stream_frame(
                        &mut seq,
                        "memory_update",
                        json!({
                            "message_id": status.message_id.to_string(),
                            "status": status.status,
                        }),
                    ));
                }
            }

            let token_usage = token_usage_event_from_text_response(&generation);
            usage = json!({
                "inputTokens": token_usage["input_tokens"],
                "outputTokens": token_usage["output_tokens"],
            });
            frames.push_str(&assistant_stream_frame(
                &mut seq,
                "token_usage",
                token_usage,
            ));
        }
        Err(err) => {
            finish_reason = "error";
            service
                .cancel_chat_message(&crate::CandidateMessageCancelRequest {
                    assistant_message_id: assistant.id,
                    conversation_id: context.id,
                    parent_message_id: parent_message.id,
                    partial_content: String::new(),
                    thinking: None,
                    restore_message_id: Some(parent_message.id),
                })
                .await
                .map_err(|cancel_error| {
                    ApiError::internal(format!(
                        "Chat generation failed ({err}) and assistant cleanup failed: {cancel_error}"
                    ))
                })?;
            frames.push_str(&assistant_stream_frame(
                &mut seq,
                "error",
                json!({
                    "message_id": assistant.id.to_string(),
                    "error": err.to_string(),
                }),
            ));
        }
    }

    frames.push_str(&assistant_stream_frame(
        &mut seq,
        "done",
        json!({ "finishReason": finish_reason, "usage": usage }),
    ));
    Ok(assistant_stream_response(frames))
}

pub(super) async fn run_structured_chat(
    state: &AppState,
    pool: &PgPool,
    user_id: Uuid,
    conversation_id: Uuid,
    user_message_id: Uuid,
    assistant_message_id: Uuid,
    memory_enabled: bool,
) -> Result<Response, ApiError> {
    let mut context = load_conversation_stream_context(pool, conversation_id, user_id).await?;
    if !memory_enabled {
        context.memory_recall_enabled = false;
        context.memory_write_enabled = false;
    }
    let row = sqlx::query(
        "SELECT id, conversation_id, parent_id, role, created_at, metadata,
                COALESCE((SELECT string_agg(part->>'text', '' ORDER BY part_index)
                          FROM jsonb_array_elements(message.parts) WITH ORDINALITY AS item(part, part_index)
                          WHERE part->>'type' = 'text'), '') AS content
         FROM chat_messages message
         WHERE id = $1 AND conversation_id = $2 AND role = 'user' AND deleted_at IS NULL",
    )
    .bind(user_message_id)
    .bind(conversation_id)
    .fetch_optional(pool)
    .await?
    .ok_or_else(|| ApiError::not_found("User message not found"))?;
    let parent_message = MessageRow {
        id: row.get("id"),
        created_at: row.get("created_at"),
        conversation_id: row.get("conversation_id"),
        parent_id: row.get("parent_id"),
        regen_group_id: None,
        role: row.get("role"),
        content: row.get("content"),
        is_active: true,
        is_deleted: false,
        thinking: None,
        metadata: row.get("metadata"),
    };
    materialize_chat_sse_response(
        state,
        pool,
        user_id,
        context,
        parent_message,
        None,
        Some(assistant_message_id),
    )
    .await
}

fn map_candidate_message_start_error(err: crate::CandidateWriteError) -> ApiError {
    match err {
        crate::CandidateWriteError::Conflict(detail)
        | crate::CandidateWriteError::OwnershipGate(detail) => ApiError::conflict(detail),
        crate::CandidateWriteError::NotFound(detail) => ApiError::not_found(detail),
        crate::CandidateWriteError::InvalidInput(detail) => ApiError::unprocessable(detail),
        crate::CandidateWriteError::MissingConfig(_)
        | crate::CandidateWriteError::Database(_)
        | crate::CandidateWriteError::Redis(_)
        | crate::CandidateWriteError::Serialization(_)
        | crate::CandidateWriteError::EmbeddingRuntime(_)
        | crate::CandidateWriteError::TextRuntime(_)
        | crate::CandidateWriteError::TableFillApplyRuntime(_)
        | crate::CandidateWriteError::TableFillEmbeddingRuntime(_)
        | crate::CandidateWriteError::ArchiveIo(_)
        | crate::CandidateWriteError::ArchivePath(_) => {
            ApiError::internal(format!("Failed to create assistant message: {err}"))
        }
    }
}

pub async fn list_messages(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<MessagesQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<MessagePageResponse>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_conversation_owned(pool, conversation_id, user.id).await?;

    let limit = bounded_message_limit(query.limit);
    let before = parse_before_cursor(query.before.as_deref())?;

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(message_page_base_query());
    builder.push_bind(conversation_id);
    builder.push(message_page_recursive_query());
    if let Some(before) = before {
        builder.push(" AND created_at < ").push_bind(before);
    }
    builder
        .push(" ORDER BY created_at DESC LIMIT ")
        .push_bind(limit + 1);

    let mut rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list messages"))?
        .into_iter()
        .map(message_row_from_pg)
        .collect::<Vec<_>>();

    let has_more = rows.len() as i64 > limit;
    if has_more {
        rows.truncate(limit as usize);
    }
    rows.reverse();

    let message_ids = rows.iter().map(|row| row.id).collect::<Vec<_>>();
    let mut media_map = load_message_media(pool, &message_ids).await?;
    let next_cursor = if has_more {
        rows.first().map(|row| row.created_at.to_rfc3339())
    } else {
        None
    };
    let messages = rows
        .into_iter()
        .map(|row| {
            let media = media_map.remove(&row.id).unwrap_or_default();
            response_from_message_row(row, media)
        })
        .collect();

    Ok(Json(MessagePageResponse {
        messages,
        next_cursor,
        has_more,
    }))
}

pub async fn send_message(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MessageCreateRequest>,
) -> Result<Response, ApiError> {
    validate_message_create_request(&body)?;
    let pool = db_pool(&state)?;
    preflight_conversation_message_send(
        pool,
        &ConversationMessageSendPreflightRequest {
            user_id: user.id,
            conversation_id,
            parent_id: body.parent_id,
            has_content: body.content.is_some(),
            sticker_id: body.sticker_id,
            media_asset_ids: body.media_asset_ids.clone(),
        },
    )
    .await
    .map_err(map_message_send_preflight_error)?;

    if !message_create_has_content_or_attachment(&body) {
        return Err(ApiError::bad_request(
            "Either content, sticker_id, or media_asset_ids is required",
        ));
    }

    let context = load_conversation_stream_context(pool, conversation_id, user.id).await?;
    let sticker = resolve_sticker_attachment(pool, body.sticker_id, user.id).await?;
    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to start message send transaction"))?;
    let conversation_locked = sqlx::query_scalar::<_, Uuid>(owned_conversation_lock_query())
        .bind(conversation_id)
        .bind(user.id)
        .fetch_optional(&mut *tx)
        .await
        .map_err(|_| ApiError::internal("Failed to lock conversation for message send"))?
        .is_some();
    if !conversation_locked {
        return Err(ApiError::not_found("Conversation not found"));
    }

    if let Some(parent_id) = body.parent_id {
        let parent_locked = sqlx::query_scalar::<_, Uuid>(message_send_parent_lock_query())
            .bind(parent_id)
            .bind(conversation_id)
            .fetch_optional(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to lock parent message for message send"))?
            .is_some();
        if !parent_locked {
            return Err(ApiError::bad_request(
                "parent_id not found in this conversation",
            ));
        }

        sqlx::query(message_send_sibling_lock_query())
            .bind(conversation_id)
            .bind(parent_id)
            .fetch_all(&mut *tx)
            .await
            .map_err(|_| ApiError::internal("Failed to lock sibling messages for message send"))?;
    }

    let user_message =
        insert_user_message_for_send(&mut tx, conversation_id, &body, sticker.as_ref()).await?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to commit message send"))?;

    materialize_chat_sse_response(&state, pool, user.id, context, user_message, None, None).await
}

pub async fn list_branches(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<BranchesQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Vec<MessageResponse>>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_conversation_owned(pool, conversation_id, user.id).await?;

    let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(message_branches_base_query());
    builder.push_bind(conversation_id);
    builder.push(" AND is_deleted = FALSE");
    push_branch_parent_filter(&mut builder, query.parent_id);
    builder.push(" ORDER BY created_at");

    let rows = builder
        .build()
        .fetch_all(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to list conversation branches"))?
        .into_iter()
        .map(message_row_from_pg)
        .collect::<Vec<_>>();

    let message_ids = rows.iter().map(|row| row.id).collect::<Vec<_>>();
    let mut media_map = load_message_media(pool, &message_ids).await?;
    let messages = rows
        .into_iter()
        .map(|row| {
            let media = media_map.remove(&row.id).unwrap_or_default();
            response_from_message_row(row, media)
        })
        .collect();

    Ok(Json(messages))
}

pub async fn regenerate_message(
    Path(message_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Response, ApiError> {
    let pool = db_pool(&state)?;
    preflight_conversation_message_regenerate(
        pool,
        &ConversationMessageRegeneratePreflightRequest {
            user_id: user.id,
            message_id,
        },
    )
    .await
    .map_err(map_message_regenerate_preflight_error)?;

    let original = load_owned_message(pool, user.id, message_id).await?;
    if original.message.role != "assistant" {
        return Err(ApiError::bad_request(
            "Can only regenerate assistant messages",
        ));
    }
    let Some(parent_id) = original.message.parent_id else {
        return Err(ApiError::bad_request(
            "Cannot regenerate: no parent message found",
        ));
    };
    let parent = load_owned_message(pool, user.id, parent_id).await?;
    if parent.message.conversation_id != original.message.conversation_id {
        return Err(ApiError::bad_request(
            "Cannot regenerate: parent message not found",
        ));
    }

    let regen_group_id = if let Some(regen_group_id) = original.message.regen_group_id {
        regen_group_id
    } else {
        sqlx::query_scalar::<_, Uuid>(regenerate_group_update_query())
            .bind(Uuid::new_v4())
            .bind(message_id)
            .fetch_one(pool)
            .await
            .map_err(|_| ApiError::internal("Failed to assign regenerate group"))?
    };
    let context =
        load_conversation_stream_context(pool, original.message.conversation_id, user.id).await?;
    materialize_chat_sse_response(
        &state,
        pool,
        user.id,
        context,
        parent.message,
        Some(regen_group_id),
        None,
    )
    .await
}

pub async fn switch_branch(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<BranchSwitchRequest>,
) -> Result<Json<MessageResponse>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_conversation_owned(pool, conversation_id, user.id).await?;
    let owned = load_owned_message(pool, user.id, body.message_id).await?;
    if owned.message.conversation_id != conversation_id {
        return Err(ApiError::bad_request(
            "Message does not belong to this conversation",
        ));
    }

    preflight_conversation_branch_switch(
        pool,
        &ConversationBranchSwitchPreflightRequest {
            user_id: user.id,
            conversation_id,
            message_id: body.message_id,
        },
    )
    .await
    .map_err(map_branch_switch_preflight_error)?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to start branch switch transaction"))?;
    let conversation_locked = sqlx::query_scalar::<_, Uuid>(
        "SELECT id FROM conversations WHERE id = $1 AND user_id = $2 FOR UPDATE",
    )
    .bind(conversation_id)
    .bind(user.id)
    .fetch_optional(tx.as_mut())
    .await
    .map_err(|_| ApiError::internal("Failed to lock conversation for branch switch"))?
    .is_some();
    if !conversation_locked {
        return Err(ApiError::not_found("Conversation not found"));
    }

    if let Some(parent_id) = owned.message.parent_id {
        let parent_locked = sqlx::query_scalar::<_, Uuid>(
            "SELECT id FROM messages
             WHERE id = $1 AND conversation_id = $2 AND is_deleted = FALSE
             FOR UPDATE",
        )
        .bind(parent_id)
        .bind(conversation_id)
        .fetch_optional(tx.as_mut())
        .await
        .map_err(|_| ApiError::internal("Failed to lock branch parent"))?
        .is_some();
        if !parent_locked {
            return Err(ApiError::not_found("Message not found"));
        }
    }

    sqlx::query(switch_branch_sibling_lock_query())
        .bind(conversation_id)
        .bind(owned.message.parent_id)
        .fetch_all(tx.as_mut())
        .await
        .map_err(|_| ApiError::internal("Failed to lock conversation branches"))?;
    sqlx::query(switch_branch_deactivate_query())
        .bind(conversation_id)
        .bind(owned.message.parent_id)
        .bind(owned.message.id)
        .execute(tx.as_mut())
        .await
        .map_err(|_| ApiError::internal("Failed to deactivate conversation branches"))?;
    let row = sqlx::query(activate_message_query())
        .bind(owned.message.id)
        .bind(conversation_id)
        .bind(owned.message.parent_id)
        .fetch_optional(tx.as_mut())
        .await
        .map_err(|_| ApiError::internal("Failed to switch conversation branch"))?
        .ok_or_else(|| ApiError::not_found("Message not found"))?;
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to commit conversation branch switch"))?;

    enrich_message(pool, message_row_from_pg(row))
        .await
        .map(Json)
}

pub async fn edit_message(
    Path(message_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<MessageEditRequest>,
) -> Result<Json<MessageResponse>, ApiError> {
    validate_message_edit_content(&body.content)?;
    let pool = db_pool(&state)?;
    preflight_conversation_message_edit(
        pool,
        &ConversationMessageEditPreflightRequest {
            user_id: user.id,
            message_id,
            update_fields: vec!["content".to_string()],
        },
    )
    .await
    .map_err(map_message_edit_preflight_error)?;

    let row = sqlx::query(update_message_content_query())
        .bind(body.content)
        .bind(message_id)
        .fetch_optional(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to edit message"))?
        .ok_or_else(|| ApiError::not_found("Message not found"))?;

    enrich_message(pool, message_row_from_pg(row))
        .await
        .map(Json)
}

pub async fn delete_message(
    Path(message_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<StatusCode, ApiError> {
    let pool = db_pool(&state)?;
    let owned = load_owned_message(pool, user.id, message_id).await?;
    preflight_conversation_message_delete(
        pool,
        &ConversationMessageDeletePreflightRequest {
            user_id: user.id,
            conversation_id: owned.message.conversation_id,
            message_id,
        },
    )
    .await
    .map_err(map_message_delete_preflight_error)?;

    let updated = sqlx::query(soft_delete_message_query())
        .bind(message_id)
        .execute(pool)
        .await
        .map_err(|_| ApiError::internal("Failed to delete message"))?
        .rows_affected();
    if updated == 0 {
        return Err(ApiError::not_found("Message not found"));
    }

    best_effort_conversation_delete_cleanup(pool, user.id, owned.character_id, &[message_id]).await;
    Ok(StatusCode::NO_CONTENT)
}

pub async fn delete_messages_from(
    Path(conversation_id): Path<Uuid>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<BatchDeleteFromHereRequest>,
) -> Result<Json<BatchDeleteResultResponse>, ApiError> {
    let pool = db_pool(&state)?;
    ensure_conversation_owned(pool, conversation_id, user.id).await?;
    let anchor = load_owned_message(pool, user.id, body.message_id).await?;
    if anchor.message.conversation_id != conversation_id {
        return Err(ApiError::bad_request(
            "Message does not belong to this conversation",
        ));
    }

    preflight_conversation_message_batch_delete(
        pool,
        &ConversationMessageBatchDeletePreflightRequest {
            user_id: user.id,
            conversation_id,
            anchor_message_id: body.message_id,
        },
    )
    .await
    .map_err(map_message_batch_delete_preflight_error)?;

    let mut tx = pool
        .begin()
        .await
        .map_err(|_| ApiError::internal("Failed to start message deletion transaction"))?;
    let conversation_locked = sqlx::query_scalar::<_, Uuid>(
        "SELECT id
         FROM conversations
         WHERE id = $1 AND user_id = $2
         FOR UPDATE",
    )
    .bind(conversation_id)
    .bind(user.id)
    .fetch_optional(tx.as_mut())
    .await
    .map_err(|_| ApiError::internal("Failed to lock conversation for message deletion"))?
    .is_some();
    if !conversation_locked {
        return Err(ApiError::not_found("Conversation not found"));
    }

    let deleted_msg_ids = sqlx::query_scalar(batch_delete_inventory_query())
        .bind(conversation_id)
        .bind(anchor.message.created_at)
        .fetch_all(tx.as_mut())
        .await
        .map_err(|_| ApiError::internal("Failed to lock conversation messages for deletion"))?;
    let deleted_count = if deleted_msg_ids.is_empty() {
        0
    } else {
        sqlx::query(batch_delete_update_query())
            .bind(conversation_id)
            .bind(&deleted_msg_ids)
            .execute(tx.as_mut())
            .await
            .map_err(|_| ApiError::internal("Failed to delete conversation messages"))?
            .rows_affected()
    };
    tx.commit()
        .await
        .map_err(|_| ApiError::internal("Failed to commit message deletion"))?;

    best_effort_conversation_delete_cleanup(pool, user.id, anchor.character_id, &deleted_msg_ids)
        .await;

    Ok(Json(BatchDeleteResultResponse { deleted_count }))
}

pub async fn import_chat_history(
    Path(conversation_id): Path<Uuid>,
    Query(query): Query<ChatImportQuery>,
    State(state): State<AppState>,
    user: AuthUser,
    multipart: Multipart,
) -> Result<Json<ChatImportResponse>, ApiError> {
    let import_format = normalized_import_format(&query.import_format);
    if expected_import_extension(&import_format).is_none() {
        return Err(ApiError::bad_request("Unsupported import format"));
    }

    let pool = db_pool(&state)?;
    let (filename, raw) = read_chat_import_multipart_file(multipart).await?;
    let file_size_bytes =
        i64::try_from(raw.len()).map_err(|_| ApiError::bad_request("Invalid import file size"))?;

    preflight_conversation_chat_import(
        pool,
        &ConversationChatImportPreflightRequest {
            user_id: user.id,
            conversation_id,
            import_format: import_format.clone(),
            filename,
            file_size_bytes,
        },
    )
    .await
    .map_err(map_chat_import_preflight_error)?;

    let (imported, parse_skipped_count) = parse_imported_messages(&import_format, &raw)?;
    let merge_stats =
        merge_imported_into_conversation(pool, conversation_id, user.id, imported).await?;
    let total_skipped = parse_skipped_count + merge_stats.skipped_count;

    Ok(Json(ChatImportResponse {
        imported_count: merge_stats.imported_count,
        skipped_count: total_skipped,
        source_format: import_format.clone(),
        message: format!(
            "Successfully imported {} messages from {}",
            merge_stats.imported_count, import_format
        ),
    }))
}

#[cfg(test)]
mod tests {
    use axum::{
        Json,
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use sqlx::{Postgres, QueryBuilder};
    use uuid::Uuid;

    use crate::CandidateWriteError;

    use super::{
        BatchDeleteFromHereRequest, BranchSwitchRequest, BranchesQuery, ChatSummaryRecallHit,
        ChatVectorRecallHit, ChunkContextSummaryHit, ChunkContextSummaryPosition,
        ConversationCreateRequest, ConversationRow, ConversationStreamContext,
        ConversationUpdateRequest, ConversationsQuery, ImportExistingMessage, ImportRegenSibling,
        ImportedChatMessage, MessageEditRequest, MessageMediaRow, MessageRow, MessagesQuery,
        NullablePatchField, RustPublicStructuredCharacter, RustPublicStructuredEvent,
        RustPublicStructuredRecallContext, RustPublicStructuredTask, activate_message_query,
        assistant_stream_frame, batch_delete_inventory_query, batch_delete_update_query,
        bounded_message_limit, chat_import_existing_active_messages_query,
        chat_import_insert_message_query, chat_import_regen_siblings_query,
        chat_import_update_parent_query, chat_vector_recall_base_query, chunk_turn_range_counts,
        combine_memory_recall_context, conversation_create_fields,
        conversation_delete_inventory_query, conversation_detail_query,
        conversation_stream_context_query, conversation_update_fields, create_conversation,
        create_conversation_query, delete_conversation, delete_conversation_query, delete_message,
        delete_messages_from, delete_vectors_by_message_ids_query, edit_message,
        expected_import_extension, format_chat_summary_recall_context,
        format_chat_vector_recall_context, format_chat_vector_recall_context_with_summaries,
        format_structured_recall_context, get_conversation, list_branches, list_conversations,
        list_conversations_base_query, list_messages, loaded_tables_with_recent_summaries,
        memory_characters_vector_recall_base_query, memory_events_vector_recall_base_query,
        memory_health_stale_insert_query, memory_mental_state_recall_query,
        memory_tasks_vector_recall_base_query, memory_world_anchor_recall_query,
        message_branches_base_query, message_history_prompt_rows_query, message_page_base_query,
        message_page_recursive_query, message_send_deactivate_siblings_query,
        message_send_parent_lock_query, message_send_sibling_lock_query,
        message_turn_counts_for_chunk_query, next_chat_summary_for_chunk_query,
        normalized_import_format, nullable_string_value, nullable_uuid_value,
        owned_conversation_lock_query, owned_message_base_query, parse_before_cursor,
        parse_import_datetime, parse_lobehub_import, parse_sillytavern_import,
        parse_source_message_ids, plan_chat_import_merge, previous_chat_summary_for_chunk_query,
        push_branch_parent_filter, push_chat_vector_recall_query,
        push_structured_vector_recall_query, recent_chat_summaries_recall_query,
        regenerate_group_update_query, response_from_conversation_row, response_from_media_row,
        response_from_message_row, soft_delete_message_query,
        source_messages_for_chunk_context_query, structured_recall_candidate_counts,
        structured_recall_table_visible, structured_recall_visibility_query, switch_branch,
        switch_branch_deactivate_query, switch_branch_sibling_lock_query,
        table_memory_cleanup_tables, table_memory_delete_all_source_ids_query,
        table_memory_remove_deleted_source_ids_query, update_conversation,
        update_conversation_returning_select_suffix, update_message_content_query,
        validate_message_edit_content,
    };
    use crate::{app::AppState, conversation_read_contracts, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000004011").expect("uuid should parse"),
            email: "conversations@example.com".to_string(),
            username: "conversations".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[test]
    fn candidate_message_start_conflict_remains_http_conflict() {
        let error = super::map_candidate_message_start_error(CandidateWriteError::Conflict(
            "Parent message is no longer active".to_string(),
        ));

        assert_eq!(error.status, StatusCode::CONFLICT);
        assert_eq!(error.detail, "Parent message is no longer active");
    }

    #[test]
    fn assistant_stream_frames_preserve_data_parts_and_finish_state() {
        let mut seq = 0;
        assert_eq!(
            assistant_stream_frame(
                &mut seq,
                "message_start",
                json!({"message_id": "message-1"}),
            ),
            "f:{\"messageId\":\"message-1\"}\n"
        );
        assert_eq!(
            assistant_stream_frame(
                &mut seq,
                "memory_recall_progress",
                json!({"status": "running"}),
            ),
            "aui-data:{\"data\":{\"status\":\"running\"},\"name\":\"memory-recall\"}\n"
        );
        assert_eq!(
            assistant_stream_frame(
                &mut seq,
                "done",
                json!({"finishReason": "error", "usage": {"inputTokens": 0, "outputTokens": 0}}),
            ),
            "d:{\"finishReason\":\"error\",\"usage\":{\"inputTokens\":0,\"outputTokens\":0}}\n"
        );
        assert_eq!(seq, 3);
    }

    #[test]
    fn assistant_stream_unknown_events_fail_explicitly() {
        let mut seq = 0;
        assert_eq!(
            assistant_stream_frame(&mut seq, "unexpected", json!({})),
            "3:\"Unsupported assistant stream event: unexpected\"\n"
        );
    }

    fn ts(value: &str) -> DateTime<Utc> {
        DateTime::parse_from_rfc3339(value)
            .expect("timestamp should parse")
            .with_timezone(&Utc)
    }

    #[test]
    fn message_send_queries_lock_the_branch_before_mutation() {
        let conversation_lock = owned_conversation_lock_query();
        assert!(conversation_lock.contains("id = $1 AND user_id = $2"));
        assert!(conversation_lock.ends_with("FOR UPDATE"));

        let parent_lock = message_send_parent_lock_query();
        assert!(parent_lock.contains("id = $1 AND conversation_id = $2"));
        assert!(parent_lock.contains("is_deleted = FALSE"));
        assert!(parent_lock.ends_with("FOR UPDATE"));

        let sibling_lock = message_send_sibling_lock_query();
        assert!(sibling_lock.contains("conversation_id = $1 AND parent_id = $2"));
        assert!(sibling_lock.contains("ORDER BY id FOR UPDATE"));

        let deactivate = message_send_deactivate_siblings_query();
        assert!(deactivate.contains("conversation_id = $1 AND parent_id = $2"));
        assert!(deactivate.contains("id != $3 AND is_active = TRUE"));
    }

    #[test]
    fn prompt_history_query_scopes_effective_active_ancestor_shape() {
        let query = message_history_prompt_rows_query();

        assert!(query.contains("WITH RECURSIVE effective_active_messages"));
        assert!(query.contains("conversation.active_message_id"));
        assert!(query.contains("JOIN chat_messages root"));
        assert!(query.contains("child.parent_id = parent.id"));
        assert!(query.contains("parent.conversation_id = child.conversation_id"));
        assert!(query.contains("deleted_at IS NULL"));
        assert!(query.contains("jsonb_array_elements(active.parts)"));
        assert!(query.contains("part->>'type' = 'text'"));
        assert!(query.contains("ORDER BY active.created_at"));
    }

    #[test]
    fn regenerate_group_assignment_preserves_the_first_concurrent_group() {
        let query = regenerate_group_update_query();

        assert!(query.contains("COALESCE(regen_group_id, $1)"));
        assert!(query.contains("WHERE id = $2"));
        assert!(query.contains("RETURNING regen_group_id"));
    }

    fn sample_conversation() -> ConversationRow {
        ConversationRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            created_at: ts("2026-01-01T00:00:00Z"),
            updated_at: ts("2026-01-01T00:00:00Z"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                .expect("uuid should parse"),
            title: Some("Test Conversation".to_string()),
            status: "active".to_string(),
            user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000000050")
                .expect("uuid should parse"),
            user_profile_name: Some("Default Profile".to_string()),
            last_message_content: Some("Hello from last message".to_string()),
            message_count: 3,
        }
    }

    fn sample_message() -> MessageRow {
        MessageRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000060").expect("uuid should parse"),
            created_at: ts("2026-01-01T02:00:00Z"),
            conversation_id: Uuid::parse_str("00000000-0000-0000-0000-000000000010")
                .expect("uuid should parse"),
            parent_id: None,
            regen_group_id: None,
            role: "assistant".to_string(),
            content: Some("final answer".to_string()),
            is_active: true,
            is_deleted: false,
            thinking: Some("internal chain".to_string()),
            metadata: Some(json!({"source": "history"})),
        }
    }

    #[test]
    fn conversation_public_handler_prep_matches_read_contract_shape() {
        let contract = conversation_read_contracts().list_response[0].clone();
        let response = response_from_conversation_row(sample_conversation())
            .expect("conversation response should materialize");

        assert_eq!(response.id.to_string(), contract.id);
        assert_eq!(response.character_id.to_string(), contract.character_id);
        assert_eq!(response.title, contract.title);
        assert_eq!(response.user_profile_name, contract.user_profile_name);
        assert_eq!(response.last_message_content, contract.last_message_content);
        assert_eq!(response.message_count, i64::from(contract.message_count));
    }

    #[test]
    fn message_public_handler_prep_preserves_history_response_shape() {
        let media = response_from_media_row(MessageMediaRow {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000070").expect("uuid should parse"),
            message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000060")
                .expect("uuid should parse"),
            media_asset_id: Uuid::parse_str("00000000-0000-0000-0000-000000000071")
                .expect("uuid should parse"),
            mime_type: "image/png".to_string(),
            filename: "image.png".to_string(),
            display_order: 0,
        });
        let response = response_from_message_row(sample_message(), vec![media]);

        assert_eq!(response.role, "assistant");
        assert_eq!(response.content.as_deref(), Some("final answer"));
        assert_eq!(response.thinking.as_deref(), Some("internal chain"));
        assert_eq!(response.metadata, Some(json!({"source": "history"})));
        assert_eq!(response.media[0].filename, "image.png");
    }

    #[test]
    fn stream_context_loads_visible_memory_recall_flags() {
        let query = conversation_stream_context_query();

        assert!(query.contains("memory_recall_enabled"));
        assert!(query.contains("memory_recall_visible_in_chat"));
        assert!(query.contains("memory_write_enabled"));
        assert!(query.contains("memory_write_visible_in_chat"));
        assert!(query.contains("ch.user_id = c.user_id"));
        assert!(query.contains("LEFT JOIN prompt_schemes ps"));
        assert!(query.contains("ps.id = ch.chat_scheme_id"));
        assert!(query.contains("ps.scope = 'chat'"));
        assert!(query.contains("generation_temperature"));
        assert!(query.contains("generation_max_tokens"));
        assert!(query.contains("reasoning_effort"));
        assert!(query.contains("enable_thinking"));
    }

    #[test]
    fn rust_public_chat_vector_recall_query_uses_pgvector_distance_ordering() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000311").expect("uuid should parse");
        let context = ConversationStreamContext {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000312").expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000313")
                .expect("uuid should parse"),
            user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000000314")
                .expect("uuid should parse"),
            memory_recall_enabled: true,
            memory_recall_visible_in_chat: true,
            memory_recall_config: None,
            memory_write_enabled: true,
            memory_write_visible_in_chat: true,
            generation_temperature: 0.7,
            generation_max_tokens: 4096,
            reasoning_effort: None,
            enable_thinking: false,
        };
        let recall_config =
            crate::character_memory_recall::default_character_memory_recall_config_payload();
        let mut builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(chat_vector_recall_base_query());

        push_chat_vector_recall_query(
            &mut builder,
            user_id,
            &context,
            &[0.1, 0.2, 0.3],
            &recall_config,
        );

        let sql = builder.sql();
        assert!(sql.contains("FROM chat_memory_vectors"));
        assert!(sql.contains("WHERE user_id = "));
        assert!(sql.contains("AND character_id = "));
        assert!(sql.contains("AND source_type = "));
        assert!(sql.contains("AND user_profile_id = "));
        assert!(sql.contains("AND embedding <=> "));
        assert!(sql.contains(" <= "));
        assert!(sql.contains("ORDER BY embedding <=> "));
        assert!(sql.contains("LIMIT"));
    }

    #[test]
    fn rust_public_chat_vector_recall_formats_prompt_context() {
        let context = format_chat_vector_recall_context(&[
            ChatVectorRecallHit {
                content: " first remembered fact ".to_string(),
                source_message_ids: Vec::new(),
            },
            ChatVectorRecallHit {
                content: "\n".to_string(),
                source_message_ids: Vec::new(),
            },
            ChatVectorRecallHit {
                content: "second remembered fact".to_string(),
                source_message_ids: Vec::new(),
            },
        ])
        .expect("non-empty recall hits should format");

        assert_eq!(context, "- first remembered fact\n- second remembered fact");
    }

    #[test]
    fn rust_public_chat_vector_recall_formats_chunk_context_summaries() {
        let context = format_chat_vector_recall_context_with_summaries(
            &[
                ChatVectorRecallHit {
                    content: "matched chunk".to_string(),
                    source_message_ids: Vec::new(),
                },
                ChatVectorRecallHit {
                    content: "second chunk".to_string(),
                    source_message_ids: Vec::new(),
                },
            ],
            &[
                ChunkContextSummaryHit {
                    conversation_id: Some(Uuid::nil()),
                    summary: "before chunk".to_string(),
                    position: ChunkContextSummaryPosition::Before,
                    chunk_index: 0,
                    turn_start: Some(1),
                    turn_end: Some(2),
                },
                ChunkContextSummaryHit {
                    conversation_id: Some(Uuid::nil()),
                    summary: "after chunk".to_string(),
                    position: ChunkContextSummaryPosition::After,
                    chunk_index: 0,
                    turn_start: Some(5),
                    turn_end: Some(6),
                },
            ],
        )
        .expect("chunk context should format");

        assert!(context.contains("[Context Summary] before chunk"));
        assert!(context.contains("[Matched Chat] matched chunk"));
        assert!(context.contains("[Context Summary] after chunk"));
        assert!(context.contains("[Matched Chat] second chunk"));
    }

    #[test]
    fn rust_public_chat_vector_recall_parses_source_message_ids_like_python() {
        let first =
            Uuid::parse_str("00000000-0000-0000-0000-000000000101").expect("uuid should parse");

        assert_eq!(
            parse_source_message_ids(Some(json!([first.to_string(), "not-a-uuid", 3, null]))),
            vec![first]
        );
        assert!(parse_source_message_ids(Some(json!({"id": first.to_string()}))).is_empty());
    }

    #[test]
    fn rust_public_chunk_context_turn_range_matches_python_formula() {
        assert_eq!(chunk_turn_range_counts(0, 2), (1, 1));
        assert_eq!(chunk_turn_range_counts(4, 6), (3, 3));
        assert_eq!(chunk_turn_range_counts(5, 8), (3, 4));
    }

    #[test]
    fn rust_public_structured_recall_queries_cover_visibility_and_builtin_tables() {
        let joined = format!(
            "{} {} {}",
            structured_recall_visibility_query(),
            memory_world_anchor_recall_query(),
            memory_mental_state_recall_query()
        );

        assert!(joined.contains("FROM memory_visibility_config"));
        assert!(joined.contains(
            "table_name IN ('world_anchor', 'mental_state', 'characters', 'events', 'tasks')"
        ));
        assert!(joined.contains("FROM memory_world_anchor"));
        assert!(joined.contains("recent_life_track"));
        assert!(joined.contains("FROM memory_mental_state"));
        assert!(joined.contains("WHERE user_id = $1 AND character_id = $2"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[test]
    fn rust_public_structured_vector_recall_query_matches_python_distance_filtering() {
        let user_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000411").expect("uuid should parse");
        let context = ConversationStreamContext {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000000412").expect("uuid should parse"),
            character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000413")
                .expect("uuid should parse"),
            user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000000414")
                .expect("uuid should parse"),
            memory_recall_enabled: true,
            memory_recall_visible_in_chat: true,
            memory_recall_config: None,
            memory_write_enabled: true,
            memory_write_visible_in_chat: true,
            generation_temperature: 0.7,
            generation_max_tokens: 4096,
            reasoning_effort: None,
            enable_thinking: false,
        };

        for base_query in [
            memory_tasks_vector_recall_base_query(),
            memory_characters_vector_recall_base_query(),
            memory_events_vector_recall_base_query(),
        ] {
            let mut builder: QueryBuilder<'_, Postgres> = QueryBuilder::new(base_query);
            push_structured_vector_recall_query(
                &mut builder,
                user_id,
                &context,
                &[0.1, 0.2, 0.3],
                0.85,
                7,
            );
            let sql = builder.sql();

            assert!(sql.contains("WHERE user_id = "));
            assert!(sql.contains("AND character_id = "));
            assert!(sql.contains("AND embedding IS NOT NULL"));
            assert!(sql.contains("AND embedding <=> "));
            assert!(sql.contains(" <= "));
            assert!(sql.contains("ORDER BY embedding <=> "));
            assert!(sql.contains("LIMIT"));
            assert!(!sql.contains("user_profile_id"));
        }
    }

    #[test]
    fn rust_public_structured_recall_visibility_defaults_to_visible() {
        let mut visibility = std::collections::HashMap::new();
        visibility.insert("mental_state".to_string(), false);

        assert!(structured_recall_table_visible(&visibility, "world_anchor"));
        assert!(!structured_recall_table_visible(
            &visibility,
            "mental_state"
        ));
    }

    #[test]
    fn rust_public_structured_recall_formats_python_memory_sections() {
        let context = RustPublicStructuredRecallContext {
            world_anchor: Some(json!({"place": "Shanghai", "tone": "warm"})),
            world_anchor_life_track: Some("Walked near the river".to_string()),
            mental_state: Some(json!({"mood": "focused"})),
            tasks: vec![RustPublicStructuredTask {
                title: "Pay rent".to_string(),
                status: "pending".to_string(),
            }],
            characters: vec![RustPublicStructuredCharacter {
                name: "Alice".to_string(),
                relationship: Some("friend".to_string()),
                recent_dynamics: Some("planning dinner".to_string()),
            }],
            events: vec![RustPublicStructuredEvent {
                title: "Kyoto trip".to_string(),
                event_date: Some(ts("2026-01-02T00:00:00Z")),
            }],
            loaded_tables: vec![
                "world_anchor".to_string(),
                "mental_state".to_string(),
                "tasks".to_string(),
                "characters".to_string(),
                "events".to_string(),
            ],
        };

        let prompt_context =
            format_structured_recall_context(&context).expect("structured context should format");

        assert!(prompt_context.contains("[World Setting]"));
        assert!(prompt_context.contains("\"place\":\"Shanghai\""));
        assert!(prompt_context.contains("[Recent Life]\nWalked near the river"));
        assert!(prompt_context.contains("[Mental State]"));
        assert!(prompt_context.contains("\"mood\":\"focused\""));
        assert!(prompt_context.contains("[Tasks]\nPay rent [pending]"));
        assert!(prompt_context.contains("[Known People]\nAlice (friend) - planning dinner"));
        assert!(prompt_context.contains("[Events]\nKyoto trip (2026-01-02T00:00:00+00:00)"));
        assert_eq!(
            structured_recall_candidate_counts(&context),
            json!({
                "world_anchor": 1,
                "mental_state": 1,
                "characters": 1,
                "events": 1,
                "tasks": 1,
            })
        );
    }

    #[test]
    fn rust_public_recall_combines_structured_and_chat_prompt_context() {
        let context = combine_memory_recall_context(
            Some("[World Setting]\n{\"place\":\"Shanghai\"}".to_string()),
            Some("- remembered chat fact".to_string()),
            Some("[Chat History Summary]\nolder context".to_string()),
        )
        .expect("combined context should format");

        assert_eq!(
            context,
            "[World Setting]\n{\"place\":\"Shanghai\"}\n\n- remembered chat fact\n\n[Chat History Summary]\nolder context"
        );
    }

    #[test]
    fn rust_public_recent_summary_formats_python_memory_section() {
        let context = format_chat_summary_recall_context(&[
            ChatSummaryRecallHit {
                conversation_id: Some(Uuid::nil()),
                summary: " older summary ".to_string(),
                turn_start: Some(2),
                turn_end: Some(4),
            },
            ChatSummaryRecallHit {
                conversation_id: Some(Uuid::nil()),
                summary: "\n".to_string(),
                turn_start: Some(5),
                turn_end: Some(7),
            },
            ChatSummaryRecallHit {
                conversation_id: Some(Uuid::nil()),
                summary: "newer summary".to_string(),
                turn_start: Some(8),
                turn_end: Some(10),
            },
        ])
        .expect("summary context should format");

        assert_eq!(
            context,
            "[Chat History Summary]\nolder summary\nnewer summary"
        );
    }

    #[test]
    fn rust_public_recent_summary_loaded_tables_match_python_trigger() {
        let loaded_tables = vec!["world_anchor".to_string(), "mental_state".to_string()];

        assert_eq!(
            loaded_tables_with_recent_summaries(&loaded_tables, 2),
            vec![
                "world_anchor".to_string(),
                "mental_state".to_string(),
                "chat_summaries".to_string(),
            ]
        );
        assert_eq!(
            loaded_tables_with_recent_summaries(&loaded_tables, 0),
            loaded_tables
        );
    }

    #[test]
    fn rust_public_recent_summary_query_stays_conversation_and_turn_scoped() {
        let query = recent_chat_summaries_recall_query();

        assert!(query.contains("FROM memory_chat_summaries"));
        assert!(query.contains("user_id = $1"));
        assert!(query.contains("character_id = $2"));
        assert!(query.contains("conversation_id = $3"));
        assert!(query.contains("turn_end IS NOT NULL"));
        assert!(query.contains("turn_end <= $4"));
        assert!(query.contains("turn_start >= $5"));
        assert!(query.contains("ORDER BY turn_start DESC"));
        assert!(query.contains("LIMIT $6"));
    }

    #[test]
    fn rust_public_chunk_context_queries_stay_source_message_and_turn_scoped() {
        let joined = format!(
            "{} {} {} {}",
            source_messages_for_chunk_context_query(),
            message_turn_counts_for_chunk_query(),
            previous_chat_summary_for_chunk_query(),
            next_chat_summary_for_chunk_query()
        );

        assert!(joined.contains("FROM chat_messages"));
        assert!(joined.contains("deleted_at IS NULL"));
        assert!(joined.contains("id::text = ANY($1::text[])"));
        assert!(joined.contains("created_at < $2"));
        assert!(joined.contains("created_at <= $3"));
        assert!(joined.contains("FROM memory_chat_summaries"));
        assert!(joined.contains("conversation_id = $3"));
        assert!(joined.contains("turn_end < $4"));
        assert!(joined.contains("turn_start > $4"));
        assert!(joined.contains("ORDER BY turn_end DESC"));
        assert!(joined.contains("ORDER BY turn_start"));
        assert!(joined.contains("LIMIT 1"));
    }

    #[test]
    fn conversation_public_handler_prep_names_read_only_query_shape() {
        let joined = format!(
            "{} {} {} {}",
            list_conversations_base_query(),
            conversation_detail_query(),
            &format!(
                "{}{}",
                message_page_base_query(),
                message_page_recursive_query()
            ),
            message_branches_base_query()
        );

        assert!(joined.contains("FROM conversations"));
        assert!(joined.contains("JOIN user_profiles"));
        assert!(joined.contains("LEFT JOIN LATERAL"));
        assert!(joined.contains("LEFT(active_stats.last_message_content, 100)"));
        assert!(joined.contains("FROM chat_messages"));
        assert!(joined.contains("WITH RECURSIVE effective_active_messages"));
        assert!(joined.contains("root.id = c.active_message_id"));
        assert!(joined.contains("child.parent_id = parent.id"));
        assert!(joined.contains("parent.conversation_id = child.conversation_id"));
        assert!(!joined.contains("INSERT"));
        assert!(!joined.contains("UPDATE"));
        assert!(!joined.contains("DELETE"));
    }

    #[test]
    fn conversation_summary_queries_use_only_effective_active_message_chains() {
        let queries = [
            list_conversations_base_query(),
            conversation_detail_query(),
            update_conversation_returning_select_suffix(),
        ];

        for query in queries {
            assert!(query.contains("WITH RECURSIVE effective_active_messages"));
            assert!(query.contains("root.id = c.active_message_id"));
            assert!(query.contains("root.conversation_id = c.id"));
            assert!(query.contains("root.deleted_at IS NULL"));
            assert!(query.contains("child.parent_id = parent.id"));
            assert!(query.contains("parent.conversation_id = child.conversation_id"));
            assert!(query.contains("parent.deleted_at IS NULL"));
            assert!(query.contains("jsonb_array_elements(active.parts)"));
            assert!(query.contains("ORDER BY active.created_at DESC, active.id DESC LIMIT 1"));
            assert!(query.contains("COUNT(*)::BIGINT FROM effective_active_messages"));
        }
    }

    #[test]
    fn message_branches_public_handler_prep_matches_python_parent_filter() {
        let mut root_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(message_branches_base_query());
        root_builder.push_bind(
            Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
        );
        root_builder.push(" AND is_deleted = FALSE");
        push_branch_parent_filter(&mut root_builder, None);
        root_builder.push(" ORDER BY created_at");
        let root_sql = root_builder.sql();
        assert!(root_sql.contains("FROM messages"));
        assert!(root_sql.contains("AND parent_id IS NULL"));
        assert!(root_sql.contains("ORDER BY created_at"));

        let mut child_builder: QueryBuilder<'_, Postgres> =
            QueryBuilder::new(message_branches_base_query());
        child_builder.push_bind(
            Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
        );
        child_builder.push(" AND is_deleted = FALSE");
        push_branch_parent_filter(
            &mut child_builder,
            Some(
                Uuid::parse_str("00000000-0000-0000-0000-000000000061").expect("uuid should parse"),
            ),
        );
        let child_sql = child_builder.sql();
        assert!(child_sql.contains("AND parent_id ="));
        assert!(!child_sql.contains("INSERT"));
        assert!(!child_sql.contains("UPDATE"));
        assert!(!child_sql.contains("DELETE"));
    }

    #[test]
    fn message_query_prep_bounds_limit_and_validates_cursor() {
        assert_eq!(bounded_message_limit(None), 50);
        assert_eq!(bounded_message_limit(Some(0)), 1);
        assert_eq!(bounded_message_limit(Some(250)), 100);
        assert!(
            parse_before_cursor(Some("2026-01-01T00:00:00Z"))
                .expect("valid cursor")
                .is_some()
        );
        let err = parse_before_cursor(Some("bad cursor")).expect_err("invalid cursor should fail");
        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "Invalid cursor format");
    }

    #[test]
    fn conversation_create_fields_match_python_exclude_unset_for_optional_nulls() {
        let character_id = "00000000-0000-0000-0000-000000000001";
        let omitted: ConversationCreateRequest =
            serde_json::from_value(json!({ "character_id": character_id }))
                .expect("omitted optional fields should parse");
        assert_eq!(conversation_create_fields(&omitted), vec!["character_id"]);
        assert_eq!(omitted.title, NullablePatchField::Missing);
        assert_eq!(omitted.user_profile_id, NullablePatchField::Missing);

        let explicit_nulls: ConversationCreateRequest = serde_json::from_value(json!({
            "character_id": character_id,
            "title": null,
            "user_profile_id": null
        }))
        .expect("explicit null optional fields should parse");
        assert_eq!(
            conversation_create_fields(&explicit_nulls),
            vec!["character_id", "title", "user_profile_id"]
        );
        assert_eq!(explicit_nulls.title, NullablePatchField::Null);
        assert_eq!(explicit_nulls.user_profile_id, NullablePatchField::Null);
        assert_eq!(nullable_string_value(&explicit_nulls.title), None);
        assert_eq!(nullable_uuid_value(&explicit_nulls.user_profile_id), None);

        let profile_id =
            Uuid::parse_str("00000000-0000-0000-0000-000000000050").expect("uuid should parse");
        let values: ConversationCreateRequest = serde_json::from_value(json!({
            "character_id": character_id,
            "title": "A new chat",
            "user_profile_id": profile_id
        }))
        .expect("value optional fields should parse");
        assert_eq!(
            conversation_create_fields(&values),
            vec!["character_id", "title", "user_profile_id"]
        );
        assert_eq!(
            nullable_string_value(&values.title).as_deref(),
            Some("A new chat")
        );
        assert_eq!(
            nullable_uuid_value(&values.user_profile_id),
            Some(profile_id)
        );
    }

    #[test]
    fn conversation_update_fields_distinguish_missing_null_and_value() {
        let omitted: ConversationUpdateRequest =
            serde_json::from_value(json!({})).expect("empty patch should parse");
        assert!(conversation_update_fields(&omitted).is_empty());
        assert_eq!(omitted.title, NullablePatchField::Missing);
        assert_eq!(omitted.status, NullablePatchField::Missing);
        assert_eq!(omitted.user_profile_id, NullablePatchField::Missing);

        let explicit_nulls: ConversationUpdateRequest = serde_json::from_value(json!({
            "title": null,
            "user_profile_id": null
        }))
        .expect("null patch should parse");
        assert_eq!(
            conversation_update_fields(&explicit_nulls),
            vec!["title", "user_profile_id"]
        );
        assert_eq!(explicit_nulls.title, NullablePatchField::Null);
        assert_eq!(explicit_nulls.user_profile_id, NullablePatchField::Null);

        let values: ConversationUpdateRequest = serde_json::from_value(json!({
            "status": "archived"
        }))
        .expect("value patch should parse");
        assert_eq!(conversation_update_fields(&values), vec!["status"]);
        assert_eq!(
            values.status,
            NullablePatchField::Value("archived".to_string())
        );
    }

    #[test]
    fn conversation_write_queries_stay_scoped_to_conversation_create_update_only() {
        let create_query = create_conversation_query();
        let joined = format!(
            "{} {}",
            create_query,
            update_conversation_returning_select_suffix()
        );

        assert!(joined.contains("INSERT INTO conversations"));
        assert!(joined.contains("'active'"));
        assert!(joined.contains("RETURNING id, created_at, updated_at"));
        assert!(joined.contains("COUNT(*)::BIGINT FROM effective_active_messages"));
        assert!(create_query.contains("FROM ai_characters"));
        assert!(create_query.contains("id = $3"));
        assert!(create_query.contains("user_id = $2"));
        assert!(!joined.contains("DELETE"));
        assert!(!joined.contains("INSERT INTO messages"));
        assert!(!joined.contains("UPDATE messages"));
        assert!(!joined.contains("branches/switch"));
        assert!(!joined.contains("regenerate"));
    }

    #[test]
    fn conversation_delete_queries_stay_scoped_and_collect_non_deleted_inventory() {
        let inventory_query = conversation_delete_inventory_query();
        let delete_query = delete_conversation_query();

        assert!(inventory_query.contains("FROM conversations c"));
        assert!(inventory_query.contains("LEFT JOIN chat_messages m"));
        assert!(inventory_query.contains("m.deleted_at IS NULL"));
        assert!(inventory_query.contains("c.id = $1"));
        assert!(inventory_query.contains("c.user_id = $2"));
        assert_eq!(
            delete_query,
            "DELETE FROM conversations WHERE id = $1 AND user_id = $2"
        );
        assert!(!delete_query.contains("DELETE FROM messages"));
        assert!(!delete_query.contains("UPDATE messages"));
    }

    #[test]
    fn conversation_delete_cleanup_queries_match_python_best_effort_scope() {
        let joined = format!(
            "{} {} {} {} {}",
            memory_health_stale_insert_query(),
            delete_vectors_by_message_ids_query(),
            table_memory_cleanup_tables().join(" "),
            table_memory_delete_all_source_ids_query("memory_characters"),
            table_memory_remove_deleted_source_ids_query("memory_characters")
        );

        assert!(joined.contains("memory_audit_log"));
        assert!(joined.contains("'message_delete_stale'"));
        assert!(joined.contains("source_message_ids"));
        assert!(joined.contains("DELETE FROM chat_memory_vectors"));
        assert!(joined.contains("source_message_ids ?| $2::text[]"));
        assert!(joined.contains("memory_characters"));
        assert!(joined.contains("memory_tasks"));
        assert!(joined.contains("memory_chat_summaries"));
        assert!(joined.contains("memory_events"));
        assert!(joined.contains("memory_generic"));
        assert!(joined.contains("jsonb_array_elements_text"));
        assert!(joined.contains("source_message_ids ?| $3::text[]"));
        assert!(!joined.contains("messages SET is_deleted"));
        assert!(!joined.contains("branches/switch"));
        assert!(!joined.contains("regenerate"));
    }

    #[test]
    fn conversation_non_streaming_message_mutation_queries_match_python_scope() {
        let joined = format!(
            "{} {} {} {} {} {}",
            owned_message_base_query(),
            update_message_content_query(),
            soft_delete_message_query(),
            batch_delete_inventory_query(),
            batch_delete_update_query(),
            activate_message_query()
        );

        assert!(joined.contains("JOIN conversations c"));
        assert!(joined.contains("c.user_id = $2"));
        assert!(joined.contains("m.is_deleted = FALSE"));
        assert!(joined.contains("SET content = $1"));
        assert!(joined.contains("SET is_deleted = TRUE"));
        assert!(joined.contains("created_at >= $2"));
        assert!(joined.contains("ORDER BY id FOR UPDATE"));
        assert!(joined.contains("id = ANY($2)"));
        assert!(joined.contains("SET is_active = TRUE"));
        assert!(activate_message_query().contains("is_deleted = FALSE"));
        assert!(switch_branch_sibling_lock_query().contains("ORDER BY id FOR UPDATE"));
        assert!(switch_branch_deactivate_query().contains("is_deleted = FALSE"));
        assert!(joined.contains("RETURNING id, created_at, conversation_id"));
        assert!(!joined.contains("INSERT INTO messages"));
        assert!(!joined.contains("regenerate"));
    }

    #[test]
    fn chat_import_format_and_queries_match_python_contract_scope() {
        assert_eq!(normalized_import_format(" SillyTavern "), "sillytavern");
        assert_eq!(expected_import_extension("sillytavern"), Some(".jsonl"));
        assert_eq!(expected_import_extension("lobehub"), Some(".json"));
        assert_eq!(expected_import_extension("unknown"), None);

        let joined = format!(
            "{} {} {} {} {}",
            owned_conversation_lock_query(),
            chat_import_existing_active_messages_query(),
            chat_import_regen_siblings_query(),
            chat_import_insert_message_query(),
            chat_import_update_parent_query()
        );
        assert!(joined.contains("id = $1 AND user_id = $2 FOR UPDATE"));
        assert!(joined.contains("WITH RECURSIVE effective_active_messages"));
        assert!(joined.contains("root.parent_id IS NULL"));
        assert!(joined.contains("child.parent_id = parent.id"));
        assert!(joined.contains("child.conversation_id = parent.conversation_id"));
        assert!(joined.contains("message.conversation_id = active.conversation_id"));
        assert!(joined.contains("ORDER BY message.created_at, message.id"));
        assert!(joined.contains("FOR UPDATE OF message"));
        assert!(joined.contains("ORDER BY id FOR UPDATE"));
        assert!(joined.contains("is_deleted = FALSE"));
        assert!(joined.contains("is_active = TRUE"));
        assert!(joined.contains("is_active = FALSE"));
        assert!(joined.contains("INSERT INTO messages"));
        assert!(joined.contains("UPDATE messages SET parent_id = $1"));
        assert!(joined.contains("metadata"));
        assert!(joined.contains("thinking"));
        assert!(!joined.contains("stream_chat_response"));
        assert!(!joined.contains("regenerate"));
    }

    #[test]
    fn chat_import_datetime_parser_matches_python_supported_shapes() {
        assert_eq!(
            parse_import_datetime("1738885605200")
                .expect("numeric timestamp")
                .timestamp_millis(),
            1_738_885_605_200
        );
        assert_eq!(
            parse_import_datetime("2026-01-01T00:00:00Z")
                .expect("rfc3339 timestamp")
                .to_rfc3339(),
            "2026-01-01T00:00:00+00:00"
        );
        assert_eq!(
            parse_import_datetime("2026-01-01T00:00:00")
                .expect("naive timestamp")
                .to_rfc3339(),
            "2026-01-01T00:00:00+00:00"
        );
        assert!(parse_import_datetime("not-a-date").is_err());
    }

    #[test]
    fn parse_sillytavern_import_preserves_skips_thinking_metadata_and_swipes() {
        let raw = br#"{"user_name":"me"}
{"is_system":true,"mes":"system","send_date":"2026-01-01T00:00:00Z"}
{"is_user":true,"mes":" hello ","send_date":"2026-01-01T00:00:01Z"}
{"is_user":false,"mes":" answer ","send_date":"2026-01-01T00:00:02Z","extra":{"reasoning":" think ","model":"gpt"},"swipe_id":1,"swipes":["alt one"," answer ","alt two"]}
{"is_user":false,"mes":"   ","send_date":"2026-01-01T00:00:03Z"}
"#;
        let (messages, skipped) = parse_sillytavern_import(raw).expect("sillytavern parse");

        assert_eq!(skipped, 2);
        assert_eq!(messages.len(), 2);
        assert_eq!(messages[0].role, "user");
        assert_eq!(messages[0].content, "hello");
        assert_eq!(messages[1].role, "assistant");
        assert_eq!(messages[1].content, "answer");
        assert_eq!(messages[1].thinking.as_deref(), Some("think"));
        assert_eq!(
            messages[1].metadata,
            json!({"source": "sillytavern", "model": "gpt"})
        );
        assert_eq!(
            messages[1].swipe_alternatives,
            vec!["alt one".to_string(), "alt two".to_string()]
        );
    }

    #[test]
    fn parse_lobehub_import_preserves_skips_reasoning_and_metadata() {
        let raw = br#"{
  "version": "2.0",
  "messages": [
    {"role":"system","content":"ignored","createdAt":"2026-01-01T00:00:00Z"},
    {"role":"assistant","tools":[{"name":"search"}],"content":"","createdAt":"2026-01-01T00:00:01Z"},
    {"role":"user","content":" hi ","createdAt":"2026-01-01T00:00:02Z"},
    {"role":"assistant","content":" ok ","createdAt":"2026-01-01T00:00:03Z","reasoning":{"content":" chain "},"model":"model-a","provider":"openai"}
  ]
}"#;
        let (messages, skipped) = parse_lobehub_import(raw).expect("lobehub parse");

        assert_eq!(skipped, 2);
        assert_eq!(messages.len(), 2);
        assert_eq!(messages[0].role, "user");
        assert_eq!(messages[0].content, "hi");
        assert_eq!(messages[1].role, "assistant");
        assert_eq!(messages[1].thinking.as_deref(), Some("chain"));
        assert_eq!(
            messages[1].metadata,
            json!({"source": "lobehub", "model": "model-a", "provider": "openai"})
        );
    }

    #[test]
    fn chat_import_merge_plan_dedupes_offsets_swipes_and_repairs_parent_chain() {
        let e1 =
            Uuid::parse_str("00000000-0000-0000-0000-000000000101").expect("uuid should parse");
        let e2 =
            Uuid::parse_str("00000000-0000-0000-0000-000000000102").expect("uuid should parse");
        let regen_group =
            Uuid::parse_str("00000000-0000-0000-0000-000000000201").expect("uuid should parse");
        let regen_sibling =
            Uuid::parse_str("00000000-0000-0000-0000-000000000202").expect("uuid should parse");
        let existing = vec![
            ImportExistingMessage {
                id: e1,
                created_at: ts("2026-01-01T00:00:00Z"),
                parent_id: None,
                regen_group_id: Some(regen_group),
                content: Some("hello".to_string()),
            },
            ImportExistingMessage {
                id: e2,
                created_at: ts("2026-01-01T00:00:03Z"),
                parent_id: Some(e1),
                regen_group_id: None,
                content: Some("tail".to_string()),
            },
        ];
        let imported = vec![
            ImportedChatMessage {
                role: "user".to_string(),
                content: "hello".to_string(),
                created_at: ts("2026-01-01T00:00:00Z"),
                thinking: None,
                metadata: json!({"source": "sillytavern"}),
                swipe_alternatives: Vec::new(),
            },
            ImportedChatMessage {
                role: "assistant".to_string(),
                content: "middle".to_string(),
                created_at: ts("2026-01-01T00:00:00Z"),
                thinking: Some("thought".to_string()),
                metadata: json!({"source": "sillytavern", "model": "gpt"}),
                swipe_alternatives: vec!["middle alt".to_string()],
            },
        ];

        let plan = plan_chat_import_merge(
            &existing,
            &[ImportRegenSibling {
                id: regen_sibling,
                regen_group_id: regen_group,
            }],
            imported,
        );

        assert_eq!(plan.skipped_count, 1);
        assert_eq!(plan.new_active_messages.len(), 1);
        assert_eq!(plan.swipe_extra_messages.len(), 1);
        let active = &plan.new_active_messages[0];
        assert_eq!(
            active.created_at,
            ts("2026-01-01T00:00:00Z") + chrono::Duration::microseconds(1)
        );
        assert_eq!(active.parent_id, Some(e1));
        assert!(active.regen_group_id.is_some());
        assert!(active.is_active);
        let swipe = &plan.swipe_extra_messages[0];
        assert_eq!(swipe.content, "middle alt");
        assert_eq!(swipe.parent_id, Some(e1));
        assert_eq!(swipe.regen_group_id, active.regen_group_id);
        assert!(!swipe.is_active);
        assert_eq!(plan.existing_parent_updates, vec![(e2, Some(active.id))]);
        assert!(plan.existing_regen_sibling_parent_updates.is_empty());
    }

    #[test]
    fn chat_import_merge_plan_never_repairs_descendants_outside_effective_chain() {
        let root = Uuid::from_u128(0x301);
        let active = Uuid::from_u128(0x302);
        let active_child = Uuid::from_u128(0x303);
        let inactive_sibling = Uuid::from_u128(0x304);
        let inactive_descendant = Uuid::from_u128(0x305);
        let regen_group = Uuid::from_u128(0x306);
        let existing = vec![
            ImportExistingMessage {
                id: root,
                created_at: ts("2026-01-01T00:00:00Z"),
                parent_id: None,
                regen_group_id: None,
                content: Some("root".to_string()),
            },
            ImportExistingMessage {
                id: active,
                created_at: ts("2026-01-01T00:00:03Z"),
                parent_id: Some(root),
                regen_group_id: Some(regen_group),
                content: Some("active".to_string()),
            },
            ImportExistingMessage {
                id: active_child,
                created_at: ts("2026-01-01T00:00:04Z"),
                parent_id: Some(active),
                regen_group_id: None,
                content: Some("active child".to_string()),
            },
        ];
        let imported = vec![ImportedChatMessage {
            role: "user".to_string(),
            content: "inserted".to_string(),
            created_at: ts("2026-01-01T00:00:02Z"),
            thinking: None,
            metadata: json!({"source": "lobehub"}),
            swipe_alternatives: Vec::new(),
        }];

        let plan = plan_chat_import_merge(
            &existing,
            &[ImportRegenSibling {
                id: inactive_sibling,
                regen_group_id: regen_group,
            }],
            imported,
        );

        let inserted_id = plan.new_active_messages[0].id;
        assert_eq!(
            plan.existing_parent_updates,
            vec![(active, Some(inserted_id))]
        );
        assert_eq!(
            plan.existing_regen_sibling_parent_updates,
            vec![(inactive_sibling, Some(inserted_id))]
        );
        assert!(
            plan.existing_parent_updates
                .iter()
                .all(|(id, _)| *id != inactive_descendant)
        );
    }

    #[test]
    fn message_edit_content_validation_rejects_empty_before_db() {
        let err = validate_message_edit_content("").expect_err("empty content should fail");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "String should have at least 1 character");
        assert!(validate_message_edit_content("hello").is_ok());
    }

    #[tokio::test]
    async fn list_conversations_valid_request_reaches_db_pool_boundary() {
        let err = list_conversations(
            Query(ConversationsQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_conversation_valid_request_reaches_db_pool_boundary() {
        let err = create_conversation(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(ConversationCreateRequest {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                    .expect("uuid should parse"),
                title: NullablePatchField::Value("New Conversation".to_string()),
                user_profile_id: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("valid create should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn create_conversation_rejects_long_title_before_db_pool_boundary() {
        let err = create_conversation(
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(ConversationCreateRequest {
                character_id: Uuid::parse_str("00000000-0000-0000-0000-000000000001")
                    .expect("uuid should parse"),
                title: NullablePatchField::Value("x".repeat(201)),
                user_profile_id: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("long title should fail before DB access");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "String should have at most 200 characters");
    }

    #[tokio::test]
    async fn update_conversation_valid_request_reaches_db_pool_boundary() {
        let err = update_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(ConversationUpdateRequest {
                title: NullablePatchField::Value("Renamed".to_string()),
                status: NullablePatchField::Missing,
                user_profile_id: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("valid update should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn update_conversation_rejects_invalid_status_before_db_pool_boundary() {
        let err = update_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(ConversationUpdateRequest {
                title: NullablePatchField::Missing,
                status: NullablePatchField::Value("deleted".to_string()),
                user_profile_id: NullablePatchField::Missing,
            }),
        )
        .await
        .expect_err("invalid status should fail before DB access");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(
            err.detail,
            "String should match pattern '^(active|archived)$'"
        );
    }

    #[tokio::test]
    async fn update_conversation_rejects_null_user_profile_before_db_pool_boundary() {
        let err = update_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(ConversationUpdateRequest {
                title: NullablePatchField::Missing,
                status: NullablePatchField::Missing,
                user_profile_id: NullablePatchField::Null,
            }),
        )
        .await
        .expect_err("null user_profile_id should fail before DB access");

        assert_eq!(err.status, StatusCode::BAD_REQUEST);
        assert_eq!(err.detail, "user_profile_id cannot be null");
    }

    #[tokio::test]
    async fn delete_conversation_valid_request_reaches_db_pool_boundary() {
        let err = delete_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid delete should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn get_conversation_valid_request_reaches_db_pool_boundary() {
        let err = get_conversation(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_messages_valid_request_reaches_db_pool_boundary() {
        let err = list_messages(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            Query(MessagesQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid request should reach db pool boundary while sidecar has no db pool");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn list_branches_valid_request_reaches_db_pool_boundary() {
        let err = list_branches(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            Query(BranchesQuery::default()),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err(
            "valid branch list request should reach db pool boundary while sidecar has no db pool",
        );

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn switch_branch_valid_request_reaches_db_pool_boundary() {
        let err = switch_branch(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(BranchSwitchRequest {
                message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000060")
                    .expect("uuid should parse"),
            }),
        )
        .await
        .expect_err("valid branch switch should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn edit_message_valid_request_reaches_db_pool_boundary() {
        let err = edit_message(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000060").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(MessageEditRequest {
                content: "edited".to_string(),
            }),
        )
        .await
        .expect_err("valid message edit should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn edit_message_rejects_empty_content_before_db_pool_boundary() {
        let err = edit_message(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000060").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(MessageEditRequest {
                content: String::new(),
            }),
        )
        .await
        .expect_err("empty message edit should fail before DB access");

        assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        assert_eq!(err.detail, "String should have at least 1 character");
    }

    #[tokio::test]
    async fn delete_message_valid_request_reaches_db_pool_boundary() {
        let err = delete_message(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000060").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
        )
        .await
        .expect_err("valid message delete should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }

    #[tokio::test]
    async fn delete_messages_from_valid_request_reaches_db_pool_boundary() {
        let err = delete_messages_from(
            Path(
                Uuid::parse_str("00000000-0000-0000-0000-000000000010").expect("uuid should parse"),
            ),
            State(AppState::test_stub(RuntimeMode::CandidateWrite)),
            sample_user(),
            Json(BatchDeleteFromHereRequest {
                message_id: Uuid::parse_str("00000000-0000-0000-0000-000000000060")
                    .expect("uuid should parse"),
            }),
        )
        .await
        .expect_err("valid delete-from should reach db pool boundary");

        assert_eq!(err.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert_eq!(err.detail, "database pool not configured");
    }
}
