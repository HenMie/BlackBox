use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sqlx::{PgPool, Postgres, QueryBuilder, Row};
use uuid::Uuid;

use super::{error::ApiError, middleware::AuthUser};
use crate::app::AppState;

const VECTOR_PREVIEW_CHARS: usize = 180;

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

fn db_pool(state: &AppState) -> Result<&PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool not configured"))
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
    builder
        .push(" ORDER BY created_at DESC LIMIT ")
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
    page_builder
        .push(" ORDER BY created_at ")
        .push(order)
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

#[cfg(test)]
mod tests {
    use axum::{
        extract::{Path, Query, State},
        http::StatusCode,
    };
    use chrono::{DateTime, Utc};
    use serde_json::json;
    use uuid::Uuid;

    use super::{
        TableFillSchemeRow, TableSchemeRow, VectorDetailPath, VectorListQuery, VectorPageQuery,
        VectorRow, build_vector_preview, clear_vectors, get_vector_detail, list_table_fill_schemes,
        list_table_schemes, list_vectors, list_vectors_base_query, list_vectors_page,
        normalize_source_message_ids, normalized_source_filter,
        response_from_table_fill_scheme_row, response_from_table_scheme_row,
        response_from_vector_row, table_fill_schemes_query, table_schemes_query, validated_limit,
        validated_offset, validated_order, vector_clear_audit_insert_query,
        vector_clear_delete_query, vector_clear_embedding_lock_reset_query,
        vector_clear_structured_embedding_queries, vector_detail_base_query,
        vector_page_base_query, vector_page_count_base_query,
    };
    use crate::{app::AppState, public_api::middleware::AuthUser};
    use blackbox_runtime_kernel::RuntimeMode;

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
    fn table_scheme_public_handler_prep_is_existing_rows_read_only_query_shape() {
        let query = table_schemes_query();

        assert!(query.contains("FROM table_schemes"));
        assert!(query.contains("WHERE user_id = $1"));
        assert!(query.contains("ORDER BY is_system DESC, created_at"));
        assert!(!query.contains("INSERT"));
        assert!(!query.contains("UPDATE"));
        assert!(!query.contains("DELETE"));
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
}
