use axum::{
    Json,
    extract::{Path, Query, State},
    http::StatusCode,
};
use chrono::{DateTime, Utc};
use reqwest::Method as ReqwestMethod;
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use sqlx::Row;
use uuid::Uuid;

use super::{
    error::{ApiError, ErrorBody},
    middleware::AuthUser,
};
use crate::{
    app::AppState,
    hindsight::{HindsightError, memory_bank_id},
};

#[derive(Debug)]
struct OwnedCharacter {
    name: String,
    memory_enabled: bool,
}

#[derive(Debug, Deserialize)]
pub struct CharacterPath {
    character_id: Uuid,
}

#[derive(Debug, Deserialize)]
pub struct ResourcePath {
    character_id: Uuid,
    resource_id: String,
}

#[derive(Debug, Deserialize)]
pub struct QueryMemoryRequest {
    mode: String,
    query: String,
    #[serde(default)]
    profile_id: Option<Uuid>,
    #[serde(default)]
    max_tokens: Option<u32>,
}

#[derive(Debug, Deserialize, Default)]
pub struct ListQuery {
    q: Option<String>,
    tags: Option<String>,
    tags_match: Option<String>,
    types: Option<String>,
    status: Option<String>,
    #[serde(rename = "type")]
    operation_type: Option<String>,
    detail: Option<String>,
    limit: Option<u32>,
    offset: Option<u32>,
}

// MARK: - OpenAPI 契约类型(iOS 客户端消费)

/// 记忆库概览的计数组(Hindsight 代理;记忆是独立服务,可单独故障)。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct MemoryOverviewCounts {
    pub memories: u64,
    pub documents: u64,
    pub mental_models: u64,
    pub operations: u64,
}

/// `GET /memory/{character_id}/overview` 响应。
/// `memory_enabled = false` 时 `status = "disabled"` 且计数全 0(不触达上游)。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct MemoryOverviewResponse {
    /// `healthy` / `disabled` / 上游健康状态透传。
    pub status: String,
    pub memory_enabled: bool,
    pub counts: MemoryOverviewCounts,
}

/// 单条记忆(Hindsight `memories/list` 透传项的常用子集)。
/// 上游是第三方服务,字段全部按可选建模,客户端对缺失/多余字段保持宽容;
/// 时间字段保持字符串形态(RFC3339,可能带小数秒),由客户端宽容解析。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryListItem {
    #[serde(default)]
    pub id: Option<String>,
    #[serde(default)]
    pub text: Option<String>,
    #[serde(default)]
    pub context: Option<String>,
    /// `world` / `experience` / `observation`。
    #[serde(default)]
    pub fact_type: Option<String>,
    /// `valid` / `invalidated`("删除"= PATCH 置 `invalidated`,见 `update_memory`)。
    #[serde(default)]
    pub state: Option<String>,
    #[serde(default)]
    pub tags: Vec<String>,
    #[serde(default)]
    pub created_at: Option<String>,
    #[serde(default)]
    pub updated_at: Option<String>,
    #[serde(default)]
    pub mentioned_at: Option<String>,
    #[serde(default)]
    pub occurred_start: Option<String>,
    #[serde(default)]
    pub occurred_end: Option<String>,
}

/// `GET /memory/{character_id}/memories` 响应信封(与上游一致)。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct MemoryListResponse {
    pub items: Vec<MemoryListItem>,
    pub total: u64,
    #[serde(default)]
    pub limit: Option<u32>,
    #[serde(default)]
    pub offset: Option<u32>,
}

/// `PATCH /memory/{character_id}/memories/{resource_id}` 请求体(Hindsight curate 子集)。
/// 记忆是 append-only 设计,没有硬删除:"删除" = `state: "invalidated"`
/// (从召回/图谱中移除但保留审计轨迹);`text` 用于纠正内容。
/// 注意:observation 类记忆是派生物,PATCH 会被上游以 400 拒绝。
#[derive(Debug, Serialize, Deserialize, utoipa::ToSchema)]
pub struct MemoryUpdateRequest {
    /// `valid`(恢复)/ `invalidated`(作废,即用户视角的删除)。
    #[serde(default)]
    pub state: Option<String>,
    #[serde(default)]
    pub text: Option<String>,
}

/// 手动记忆内容上限(字符数)。
const MANUAL_MEMORY_MAX_CONTENT_CHARS: usize = 4000;
const MAX_HINDSIGHT_RESOURCE_ID_LEN: usize = 256;

/// `POST /memory/{character_id}/memories` 请求体(「告诉 TA 要记住的事」)。
/// 手动写入的记忆不绑定任何会话:不带 `document_id` / `conversation_id`,
/// 删除会话窗口不会清理它;归因靠 `profile:{uuid}` tag 与 metadata。
#[derive(Debug, Deserialize, utoipa::ToSchema)]
pub struct ManualMemoryRequest {
    /// 要记住的内容;trim 后非空,上限 4000 字符。
    pub content: String,
    /// 来源用户身份 id,必须是当前用户的 profile。
    pub user_profile_id: Uuid,
}

/// `POST /memory/{character_id}/memories` 响应(202)。
/// retain 是异步的;`operation_id` 可经 `GET .../operations/{resource_id}` 轮询进度。
#[derive(Debug, Serialize, utoipa::ToSchema)]
pub struct ManualMemoryResponse {
    pub operation_id: String,
}

fn db_pool(state: &AppState) -> Result<&sqlx::PgPool, ApiError> {
    state
        .db_pool
        .as_ref()
        .ok_or_else(|| ApiError::internal("database pool is not configured"))
}

fn map_hindsight_error(error: HindsightError) -> ApiError {
    eprintln!("Hindsight request failed: {error}");
    ApiError {
        status: error.status(),
        detail: error.public_detail(),
        code: None,
    }
}

fn validate_hindsight_resource_id(resource_id: &str) -> Result<&str, ApiError> {
    if resource_id.is_empty()
        || resource_id.len() > MAX_HINDSIGHT_RESOURCE_ID_LEN
        || matches!(resource_id, "." | "..")
        || resource_id
            .chars()
            .any(|ch| ch == '/' || ch == '\\' || ch.is_control())
    {
        return Err(ApiError::unprocessable("Invalid resource_id"));
    }
    Ok(resource_id)
}

fn sanitize_hindsight_response(value: &mut Value) {
    match value {
        Value::Object(object) => {
            object.remove("bank_id");
            for value in object.values_mut() {
                sanitize_hindsight_response(value);
            }
        }
        Value::Array(values) => {
            for value in values {
                sanitize_hindsight_response(value);
            }
        }
        _ => {}
    }
}

fn sanitized(mut value: Value) -> Json<Value> {
    sanitize_hindsight_response(&mut value);
    Json(value)
}

async fn owned_character(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<OwnedCharacter, ApiError> {
    let row = sqlx::query(
        "SELECT name, COALESCE(memory_enabled, FALSE) AS memory_enabled \
         FROM ai_characters WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(character_id)
    .bind(user_id)
    .fetch_optional(db_pool(state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to load memory character"))?
    .ok_or_else(|| ApiError::not_found("Ai Character not found"))?;

    Ok(OwnedCharacter {
        name: row.get("name"),
        memory_enabled: row.get("memory_enabled"),
    })
}

async fn verify_profile(state: &AppState, user_id: Uuid, profile_id: Uuid) -> Result<(), ApiError> {
    let exists = sqlx::query_scalar::<_, bool>(
        "SELECT EXISTS(SELECT 1 FROM user_profiles WHERE id = $1 AND user_id = $2)",
    )
    .bind(profile_id)
    .bind(user_id)
    .fetch_one(db_pool(state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to validate user profile"))?;
    if !exists {
        return Err(ApiError::not_found("User profile not found"));
    }
    Ok(())
}

/// 校验 profile 属于当前用户并取回显示名(归属校验与取名合并为一次查询,
/// 语义与 `verify_profile` 一致:不属于当前用户返回 404)。
async fn owned_profile_name(
    state: &AppState,
    user_id: Uuid,
    profile_id: Uuid,
) -> Result<String, ApiError> {
    sqlx::query_scalar::<_, String>(
        "SELECT username FROM user_profiles WHERE id = $1 AND user_id = $2 LIMIT 1",
    )
    .bind(profile_id)
    .bind(user_id)
    .fetch_optional(db_pool(state)?)
    .await
    .map_err(|_| ApiError::internal("Failed to validate user profile"))?
    .ok_or_else(|| ApiError::not_found("User profile not found"))
}

fn normalize_manual_memory_content(content: &str) -> Result<String, ApiError> {
    let trimmed = content.trim();
    if trimmed.is_empty() {
        return Err(ApiError::unprocessable("content cannot be empty"));
    }
    if trimmed.chars().count() > MANUAL_MEMORY_MAX_CONTENT_CHARS {
        return Err(ApiError::unprocessable(format!(
            "content cannot exceed {MANUAL_MEMORY_MAX_CONTENT_CHARS} characters"
        )));
    }
    Ok(trimmed.to_string())
}

/// 手动记忆的 Hindsight retain 请求体,形状对齐聊天回合写入
/// (`retain_hindsight_chat_turn`),但不带 `document_id` / 会话 tag:
/// 手动记忆不绑定任何会话,删除会话窗口不应清掉它。
fn manual_memory_retain_body(
    content: &str,
    profile_id: Uuid,
    profile_name: &str,
    operation_id: Uuid,
    timestamp: DateTime<Utc>,
) -> Value {
    let profile_tag = format!("profile:{profile_id}");
    json!({
        "async": true,
        "operation_id": operation_id,
        "items": [{
            "content": content,
            "timestamp": timestamp.to_rfc3339(),
            "context": format!(
                "User profile {profile_name} explicitly asked the character to remember this"
            ),
            "metadata": {
                "source": "manual",
                "profile_id": profile_id.to_string(),
                "profile_name": profile_name
            },
            "tags": [profile_tag.clone(), "source:manual"],
            "observation_scopes": [[profile_tag]],
            "update_mode": "append"
        }]
    })
}

async fn ensure_bank(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
    character: &OwnedCharacter,
) -> Result<String, ApiError> {
    let bank_id = memory_bank_id(user_id, character_id);
    state
        .hindsight
        .bank_request(
            ReqwestMethod::PUT,
            &bank_id,
            &[],
            &[],
            Some(json!({
                "name": character.name,
                "enable_observations": true,
                "enable_temporal_retrieval": true,
                "enable_graph_retrieval": true,
                "enable_reranking": true
            })),
        )
        .await
        .map_err(map_hindsight_error)?;
    Ok(bank_id)
}

async fn bank_for_request(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
) -> Result<(String, OwnedCharacter), ApiError> {
    let character = owned_character(state, user_id, character_id).await?;
    if !character.memory_enabled {
        return Err(ApiError::conflict("Memory is disabled for this character"));
    }
    let bank_id = ensure_bank(state, user_id, character_id, &character).await?;
    Ok((bank_id, character))
}

fn push_list_query(query: &ListQuery, output: &mut Vec<(String, String)>) {
    if let Some(q) = query
        .q
        .as_deref()
        .map(str::trim)
        .filter(|value| !value.is_empty())
    {
        output.push(("q".to_string(), q.to_string()));
    }
    for (name, value) in [
        ("tags_match", query.tags_match.as_ref()),
        ("status", query.status.as_ref()),
        ("type", query.operation_type.as_ref()),
        ("detail", query.detail.as_ref()),
    ] {
        if let Some(value) = value {
            output.push((name.to_string(), value.clone()));
        }
    }
    if let Some(types) = &query.types {
        for value in types
            .split(',')
            .map(str::trim)
            .filter(|value| !value.is_empty())
        {
            output.push(("types".to_string(), value.to_string()));
        }
    }
    if let Some(tags) = &query.tags {
        for value in tags
            .split(',')
            .map(str::trim)
            .filter(|value| !value.is_empty())
        {
            output.push(("tags".to_string(), value.to_string()));
        }
    }
    if let Some(limit) = query.limit {
        output.push(("limit".to_string(), limit.clamp(1, 100).to_string()));
    }
    if let Some(offset) = query.offset {
        output.push(("offset".to_string(), offset.to_string()));
    }
}

async fn proxy(
    state: &AppState,
    user_id: Uuid,
    character_id: Uuid,
    method: ReqwestMethod,
    path: &[&str],
    query: Vec<(String, String)>,
    body: Option<Value>,
) -> Result<Json<Value>, ApiError> {
    let (bank_id, _) = bank_for_request(state, user_id, character_id).await?;
    let response = state
        .hindsight
        .bank_request(method, &bank_id, path, &query, body)
        .await
        .map_err(map_hindsight_error)?;
    Ok(sanitized(response))
}

#[utoipa::path(
    get,
    path = "/api/v1/memory/{character_id}/overview",
    tag = "memory",
    params(("character_id" = Uuid, Path, description = "Character id")),
    responses(
        (status = 200, description = "Memory bank overview; status \"disabled\" (zero counts) when memory is switched off for this character", body = MemoryOverviewResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn overview(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let character = owned_character(&state, user.id, character_id).await?;
    if !character.memory_enabled {
        return Ok(Json(json!({
            "status": "disabled",
            "memory_enabled": false,
            "counts": {
                "memories": 0,
                "documents": 0,
                "mental_models": 0,
                "operations": 0
            }
        })));
    }
    let bank_id = ensure_bank(&state, user.id, character_id, &character).await?;
    let health = state
        .hindsight
        .health_ready()
        .await
        .map_err(map_hindsight_error)?;
    let one = vec![("limit".to_string(), "1".to_string())];
    let mental_model_page = vec![
        ("limit".to_string(), "1000".to_string()),
        ("detail".to_string(), "metadata".to_string()),
    ];
    let memories = state
        .hindsight
        .bank_request(
            ReqwestMethod::GET,
            &bank_id,
            &["memories", "list"],
            &one,
            None,
        )
        .await
        .map_err(map_hindsight_error)?;
    let documents = state
        .hindsight
        .bank_request(ReqwestMethod::GET, &bank_id, &["documents"], &one, None)
        .await
        .map_err(map_hindsight_error)?;
    let mental_models = state
        .hindsight
        .bank_request(
            ReqwestMethod::GET,
            &bank_id,
            &["mental-models"],
            &mental_model_page,
            None,
        )
        .await
        .map_err(map_hindsight_error)?;
    let operations = state
        .hindsight
        .bank_request(ReqwestMethod::GET, &bank_id, &["operations"], &one, None)
        .await
        .map_err(map_hindsight_error)?;

    Ok(Json(json!({
        "status": health.get("status").and_then(Value::as_str).unwrap_or("healthy"),
        "memory_enabled": character.memory_enabled,
        "counts": {
            "memories": memories.get("total").and_then(Value::as_u64).unwrap_or(0),
            "documents": documents.get("total").and_then(Value::as_u64).unwrap_or(0),
            "mental_models": mental_models.get("items").and_then(Value::as_array).map_or(0, Vec::len),
            "operations": operations.get("total").and_then(Value::as_u64).unwrap_or(0)
        }
    })))
}

pub async fn query_memory(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(request): Json<QueryMemoryRequest>,
) -> Result<Json<Value>, ApiError> {
    let query = request.query.trim();
    if query.is_empty() {
        return Err(ApiError::unprocessable("query cannot be empty"));
    }
    if let Some(profile_id) = request.profile_id {
        verify_profile(&state, user.id, profile_id).await?;
    }
    let endpoint = match request.mode.as_str() {
        "recall" => vec!["memories", "recall"],
        "reflect" => vec!["reflect"],
        _ => return Err(ApiError::unprocessable("mode must be recall or reflect")),
    };
    let mut body = Map::new();
    body.insert("query".to_string(), Value::String(query.to_string()));
    if let Some(max_tokens) = request.max_tokens {
        body.insert(
            "max_tokens".to_string(),
            Value::Number(max_tokens.clamp(1, 16_384).into()),
        );
    }
    if let Some(profile_id) = request.profile_id {
        body.insert("tags".to_string(), json!([format!("profile:{profile_id}")]));
        body.insert(
            "tags_match".to_string(),
            Value::String("all_strict".to_string()),
        );
    }
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::POST,
        &endpoint,
        vec![],
        Some(Value::Object(body)),
    )
    .await
}

#[utoipa::path(
    get,
    path = "/api/v1/memory/{character_id}/memories",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("q" = Option<String>, Query, description = "Optional server-side text search query"),
        ("limit" = Option<u32>, Query, description = "Page size (clamped to 1-100 upstream)"),
        ("offset" = Option<u32>, Query, description = "Page offset"),
    ),
    responses(
        (status = 200, description = "Memory units; invalidated rows may be included (filter client-side via item state)", body = MemoryListResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn list_memories(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["memories", "list"],
        params,
        None,
    )
    .await
}

#[utoipa::path(
    post,
    path = "/api/v1/memory/{character_id}/memories",
    tag = "memory",
    params(("character_id" = Uuid, Path, description = "Character id")),
    request_body = ManualMemoryRequest,
    responses(
        (status = 202, description = "Manual memory accepted for asynchronous retain; poll GET .../operations/{resource_id} with the returned operation_id for completion", body = ManualMemoryResponse),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character or user profile not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 422, description = "content is blank or too long", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn create_manual_memory(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(request): Json<ManualMemoryRequest>,
) -> Result<(StatusCode, Json<ManualMemoryResponse>), ApiError> {
    let content = normalize_manual_memory_content(&request.content)?;
    let (bank_id, _) = bank_for_request(&state, user.id, character_id).await?;
    let profile_name = owned_profile_name(&state, user.id, request.user_profile_id).await?;
    let requested_operation_id = Uuid::new_v4();
    let response = state
        .hindsight
        .bank_request(
            ReqwestMethod::POST,
            &bank_id,
            &["memories"],
            &[],
            Some(manual_memory_retain_body(
                &content,
                request.user_profile_id,
                &profile_name,
                requested_operation_id,
                Utc::now(),
            )),
        )
        .await
        .map_err(map_hindsight_error)?;
    let operation_id = response
        .get("operation_id")
        .and_then(Value::as_str)
        .map(str::to_string)
        .ok_or_else(|| ApiError::internal("Hindsight retain response is missing operation_id"))?;
    Ok((
        StatusCode::ACCEPTED,
        Json(ManualMemoryResponse { operation_id }),
    ))
}

pub async fn get_memory(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["memories", resource_id],
        vec![],
        None,
    )
    .await
}

#[utoipa::path(
    patch,
    path = "/api/v1/memory/{character_id}/memories/{resource_id}",
    tag = "memory",
    params(
        ("character_id" = Uuid, Path, description = "Character id"),
        ("resource_id" = String, Path, description = "Memory unit id"),
    ),
    request_body = MemoryUpdateRequest,
    responses(
        (status = 200, description = "Memory curated upstream; body is the raw upstream payload", body = Value),
        (status = 400, description = "Cannot curate this unit (e.g. derived observation)", body = ErrorBody),
        (status = 401, description = "Missing or invalid access token", body = ErrorBody),
        (status = 404, description = "Character not found", body = ErrorBody),
        (status = 409, description = "Memory is disabled for this character", body = ErrorBody),
        (status = 503, description = "Hindsight memory service unavailable", body = ErrorBody),
    ),
    security(("bearer_auth" = []))
)]
pub async fn update_memory(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["memories", resource_id],
        vec![],
        Some(body),
    )
    .await
}

pub async fn memory_history(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["memories", resource_id, "history"],
        vec![],
        None,
    )
    .await
}

pub async fn clear_memory_observations(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["memories", resource_id, "observations"],
        vec![],
        None,
    )
    .await
}

pub async fn list_documents(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["documents"],
        params,
        None,
    )
    .await
}

pub async fn get_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["documents", resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn update_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["documents", resource_id],
        vec![],
        Some(body),
    )
    .await
}

pub async fn delete_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["documents", resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn document_chunks(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["documents", resource_id, "chunks"],
        vec![],
        None,
    )
    .await
}

pub async fn reprocess_document(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["documents", resource_id, "reprocess"],
        vec![],
        None,
    )
    .await
}

pub async fn list_mental_models(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["mental-models"],
        params,
        None,
    )
    .await
}

pub async fn create_mental_model(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::POST,
        &["mental-models"],
        vec![],
        Some(body),
    )
    .await
}

pub async fn get_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["mental-models", resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn update_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
    Json(body): Json<Value>,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::PATCH,
        &["mental-models", resource_id],
        vec![],
        Some(body),
    )
    .await
}

pub async fn delete_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["mental-models", resource_id],
        vec![],
        None,
    )
    .await
}

async fn mental_model_action(
    state: &AppState,
    user: &AuthUser,
    path: ResourcePath,
    action: &str,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["mental-models", resource_id, action],
        vec![],
        None,
    )
    .await
}

pub async fn refresh_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    mental_model_action(&state, &user, path, "refresh").await
}

pub async fn clear_mental_model(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    mental_model_action(&state, &user, path, "clear").await
}

pub async fn mental_model_history(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["mental-models", resource_id, "history"],
        vec![],
        None,
    )
    .await
}

pub async fn list_operations(
    Path(CharacterPath { character_id }): Path<CharacterPath>,
    Query(query): Query<ListQuery>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let mut params = Vec::new();
    push_list_query(&query, &mut params);
    proxy(
        &state,
        user.id,
        character_id,
        ReqwestMethod::GET,
        &["operations"],
        params,
        None,
    )
    .await
}

pub async fn get_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::GET,
        &["operations", resource_id],
        vec![],
        None,
    )
    .await
}

pub async fn retry_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::POST,
        &["operations", resource_id, "retry"],
        vec![],
        None,
    )
    .await
}

pub async fn cancel_operation(
    Path(path): Path<ResourcePath>,
    State(state): State<AppState>,
    user: AuthUser,
) -> Result<Json<Value>, ApiError> {
    let resource_id = validate_hindsight_resource_id(&path.resource_id)?;
    proxy(
        &state,
        user.id,
        path.character_id,
        ReqwestMethod::DELETE,
        &["operations", resource_id],
        vec![],
        None,
    )
    .await
}

#[cfg(test)]
mod tests {
    use std::sync::{Arc, Mutex};

    use async_trait::async_trait;
    use axum::{
        Json,
        extract::{Path, State},
        http::StatusCode,
    };
    use chrono::Utc;
    use serde_json::{Value, json};
    use uuid::Uuid;

    use super::{
        CharacterPath, ManualMemoryRequest, ResourcePath, cancel_operation,
        clear_memory_observations, create_manual_memory, delete_document, get_document, get_memory,
        get_mental_model, get_operation, manual_memory_retain_body, memory_history,
        normalize_manual_memory_content, refresh_mental_model, sanitize_hindsight_response,
        update_memory, validate_hindsight_resource_id,
    };
    use crate::{
        app::AppState,
        hindsight::{HindsightError, HindsightPort},
        public_api::middleware::AuthUser,
    };

    #[test]
    fn upstream_bank_ids_are_never_exposed() {
        let mut value = json!({
            "bank_id": "secret",
            "items": [{"bank_id": "secret", "content": "hello"}]
        });
        sanitize_hindsight_response(&mut value);
        assert_eq!(value, json!({"items": [{"content": "hello"}]}));
    }

    fn sample_user() -> AuthUser {
        AuthUser {
            id: Uuid::parse_str("00000000-0000-0000-0000-000000004011").expect("uuid should parse"),
            email: "memory@example.com".to_string(),
            username: "memory".to_string(),
            timezone: "Asia/Shanghai".to_string(),
            display_settings: json!({}),
            status: "active".to_string(),
            role: "user".to_string(),
            last_online_at: Some(Utc::now()),
        }
    }

    #[test]
    fn manual_memory_content_must_be_non_blank_and_bounded() {
        let blank = normalize_manual_memory_content("   \n\t ").expect_err("blank rejected");
        assert_eq!(blank.status, StatusCode::UNPROCESSABLE_ENTITY);

        let oversized =
            normalize_manual_memory_content(&"a".repeat(4001)).expect_err("oversized rejected");
        assert_eq!(oversized.status, StatusCode::UNPROCESSABLE_ENTITY);

        let normalized = normalize_manual_memory_content("  她怕打雷  ").expect("valid content");
        assert_eq!(normalized, "她怕打雷");
        assert_eq!(
            normalize_manual_memory_content(&"a".repeat(4000)).expect("boundary accepted"),
            "a".repeat(4000)
        );
    }

    #[test]
    fn manual_memory_retain_body_carries_manual_attribution_without_conversation_binding() {
        let profile_id = Uuid::parse_str("00000000-0000-0000-0000-000000004013").expect("uuid");
        let operation_id = Uuid::parse_str("00000000-0000-0000-0000-000000004014").expect("uuid");
        let timestamp = Utc::now();
        let body =
            manual_memory_retain_body("她怕打雷", profile_id, "小安", operation_id, timestamp);

        assert_eq!(body["async"], true);
        assert_eq!(body["operation_id"], operation_id.to_string());
        let item = &body["items"][0];
        assert_eq!(item["content"], "她怕打雷");
        assert_eq!(item["timestamp"], timestamp.to_rfc3339());
        assert_eq!(
            item["context"],
            "User profile 小安 explicitly asked the character to remember this"
        );
        assert_eq!(
            item["tags"],
            json!([format!("profile:{profile_id}"), "source:manual"])
        );
        assert_eq!(
            item["metadata"],
            json!({
                "source": "manual",
                "profile_id": profile_id.to_string(),
                "profile_name": "小安"
            })
        );
        assert_eq!(
            item["observation_scopes"],
            json!([[format!("profile:{profile_id}")]])
        );
        assert_eq!(item["update_mode"], "append");
        // 手动记忆不绑定任何会话:没有 document_id,也没有 conversation:* tag。
        assert!(item.get("document_id").is_none());
        assert!(
            !item["tags"]
                .as_array()
                .expect("tags array")
                .iter()
                .any(|tag| tag
                    .as_str()
                    .is_some_and(|tag| tag.starts_with("conversation:")))
        );
    }

    #[derive(Debug, Clone, PartialEq, Eq)]
    struct RecordedHindsightRequest {
        method: String,
        bank_id: String,
        path: Vec<String>,
    }

    struct ScriptedHindsight {
        requests: Arc<Mutex<Vec<RecordedHindsightRequest>>>,
    }

    impl ScriptedHindsight {
        fn recording() -> (Self, Arc<Mutex<Vec<RecordedHindsightRequest>>>) {
            let requests = Arc::new(Mutex::new(Vec::new()));
            (
                Self {
                    requests: Arc::clone(&requests),
                },
                requests,
            )
        }
    }

    #[async_trait]
    impl HindsightPort for ScriptedHindsight {
        async fn health_ready(&self) -> Result<Value, HindsightError> {
            Ok(json!({"status": "healthy"}))
        }

        async fn bank_request(
            &self,
            method: reqwest::Method,
            bank_id: &str,
            path: &[&str],
            _query: &[(String, String)],
            _body: Option<Value>,
        ) -> Result<Value, HindsightError> {
            self.requests
                .lock()
                .expect("requests lock")
                .push(RecordedHindsightRequest {
                    method: method.to_string(),
                    bank_id: bank_id.to_string(),
                    path: path.iter().map(ToString::to_string).collect(),
                });
            Ok(json!({"operation_id": Uuid::new_v4().to_string()}))
        }
    }

    fn manual_memory_request(content: &str) -> ManualMemoryRequest {
        ManualMemoryRequest {
            content: content.to_string(),
            user_profile_id: Uuid::parse_str("00000000-0000-0000-0000-000000004013").expect("uuid"),
        }
    }

    #[tokio::test]
    async fn create_manual_memory_rejects_blank_content_before_touching_state() {
        let state = AppState::test_stub();

        let error = create_manual_memory(
            Path(CharacterPath {
                character_id: Uuid::new_v4(),
            }),
            State(state),
            sample_user(),
            Json(manual_memory_request("   ")),
        )
        .await
        .expect_err("blank content must be rejected");

        assert_eq!(error.status, StatusCode::UNPROCESSABLE_ENTITY);
    }

    #[tokio::test]
    async fn create_manual_memory_verifies_ownership_before_any_hindsight_write() {
        let (stub, requests) = ScriptedHindsight::recording();
        let mut state = AppState::test_stub();
        state.hindsight = Arc::new(stub);
        // test_stub 没有 db pool:归属校验(character/profile)必然失败,
        // 关键是任何归属失败都不能产生 Hindsight 写入。
        let error = create_manual_memory(
            Path(CharacterPath {
                character_id: Uuid::new_v4(),
            }),
            State(state),
            sample_user(),
            Json(manual_memory_request("她怕打雷")),
        )
        .await
        .expect_err("ownership check must fail without a readable database");

        assert_eq!(error.status, StatusCode::INTERNAL_SERVER_ERROR);
        assert!(
            requests.lock().expect("requests lock").is_empty(),
            "no Hindsight request may be issued when ownership cannot be verified"
        );
    }

    #[test]
    fn push_list_query_trims_and_omits_blank_search_query() {
        let mut params = Vec::new();
        super::push_list_query(
            &super::ListQuery {
                q: Some("  香菜  ".to_string()),
                limit: Some(50),
                offset: Some(0),
                ..super::ListQuery::default()
            },
            &mut params,
        );
        assert_eq!(
            params,
            vec![
                ("q".to_string(), "香菜".to_string()),
                ("limit".to_string(), "50".to_string()),
                ("offset".to_string(), "0".to_string()),
            ]
        );

        let mut blank_params = Vec::new();
        super::push_list_query(
            &super::ListQuery {
                q: Some("   ".to_string()),
                ..super::ListQuery::default()
            },
            &mut blank_params,
        );
        assert!(blank_params.is_empty());
    }

    #[test]
    fn validate_hindsight_resource_id_rejects_unsafe_segments_and_accepts_normal_ids() {
        let oversized = "a".repeat(257);
        for invalid in [
            "",
            ".",
            "..",
            "a/b",
            "a\\b",
            "mem\0id",
            "mem\nid",
            "mem\rid",
            oversized.as_str(),
        ] {
            let err = validate_hindsight_resource_id(invalid).expect_err(&format!(
                "expected invalid resource_id to fail: {invalid:?}"
            ));
            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        }

        let max_len = "a".repeat(256);
        for valid in [
            "mem_123",
            "11111111-2222-3333-4444-555555555555",
            "conversation:00000000-0000-0000-0000-000000000001",
            "diary:2026-12-07",
            "v1.2.3",
            max_len.as_str(),
        ] {
            assert_eq!(
                validate_hindsight_resource_id(valid).expect("valid resource_id should pass"),
                valid
            );
        }
    }

    #[tokio::test]
    async fn resource_path_handlers_reject_invalid_resource_id_before_hindsight() {
        let (stub, requests) = ScriptedHindsight::recording();
        let mut state = AppState::test_stub();
        state.hindsight = Arc::new(stub);
        let character_id = Uuid::new_v4();
        let bad_path = || {
            Path(ResourcePath {
                character_id,
                resource_id: "..".to_string(),
            })
        };

        for err in [
            get_memory(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_memory should reject .."),
            update_memory(
                bad_path(),
                State(state.clone()),
                sample_user(),
                Json(json!({"state": "invalidated"})),
            )
            .await
            .expect_err("update_memory should reject .."),
            memory_history(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("memory_history should reject .."),
            clear_memory_observations(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("clear_memory_observations should reject .."),
            get_document(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_document should reject .."),
            delete_document(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("delete_document should reject .."),
            get_mental_model(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_mental_model should reject .."),
            refresh_mental_model(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("refresh_mental_model should reject .."),
            get_operation(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("get_operation should reject .."),
            cancel_operation(bad_path(), State(state.clone()), sample_user())
                .await
                .expect_err("cancel_operation should reject .."),
        ] {
            assert_eq!(err.status, StatusCode::UNPROCESSABLE_ENTITY);
        }

        assert!(
            requests.lock().expect("requests lock").is_empty(),
            "invalid resource_id must fail before touching Hindsight"
        );
    }
}
